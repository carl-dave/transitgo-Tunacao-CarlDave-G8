from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from .models import BoardingLog, BusRoute, RouteSchedule, TransitPass


class RouteAndScheduleTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username='op1', email='op1@transitgo.test', password='Password123!', first_name='Op', last_name='One'
        )
        UserProfile.objects.create(user=self.operator, role='operator')

        self.other_operator = User.objects.create_user(
            username='op2', email='op2@transitgo.test', password='Password123!', first_name='Op', last_name='Two'
        )
        UserProfile.objects.create(user=self.other_operator, role='operator')

        self.commuter = User.objects.create_user(
            username='commuter1', email='commuter1@transitgo.test', password='Password123!', first_name='Com', last_name='One'
        )
        UserProfile.objects.create(user=self.commuter, role='commuter')

        self.route = BusRoute.objects.create(
            route_code='RT-101',
            name='Campus Express',
            origin='Central Terminal',
            destination='University Gate',
            weekly_price='150.00',
            monthly_price='500.00',
            yearly_price='5000.00',
            operator=self.operator,
        )

    def test_commuter_cannot_create_route(self):
        self.client.login(username='commuter1', password='Password123!')
        response = self.client.post(reverse('route_create'), {
            'route_code': 'RT-202',
            'name': 'City Loop',
            'origin': 'North Hub',
            'destination': 'South Hub',
            'weekly_price': '120.00',
            'monthly_price': '400.00',
            'yearly_price': '4000.00',
            'is_active': True,
        })
        self.assertRedirects(response, reverse('dashboard_redirect'), fetch_redirect_response=False)
        self.assertFalse(BusRoute.objects.filter(route_code='RT-202').exists())

    def test_operator_crud_route_and_schedule(self):
        self.client.login(username='op1', password='Password123!')

        res_create = self.client.post(reverse('route_create'), {
            'route_code': 'rt-202',
            'name': 'City Loop',
            'origin': 'North Hub',
            'destination': 'South Hub',
            'weekly_price': '120.00',
            'monthly_price': '400.00',
            'yearly_price': '4000.00',
            'is_active': True,
        })
        created_route = BusRoute.objects.get(route_code='RT-202')
        self.assertRedirects(res_create, reverse('route_detail', args=[created_route.pk]))

        res_sched = self.client.post(reverse('schedule_create', args=[created_route.pk]), {
            'departure_time': '07:30',
            'days_of_week': 'Mon - Fri',
            'bus_label': 'Bus 202 - Aircon',
        })
        self.assertRedirects(res_sched, reverse('route_detail', args=[created_route.pk]))
        self.assertEqual(RouteSchedule.objects.filter(route=created_route).count(), 1)

        res_update = self.client.post(reverse('route_update', args=[created_route.pk]), {
            'route_code': 'RT-202',
            'name': 'City Loop Express',
            'origin': 'North Hub',
            'destination': 'South Hub',
            'weekly_price': '130.00',
            'monthly_price': '420.00',
            'yearly_price': '4200.00',
            'is_active': True,
        })
        self.assertRedirects(res_update, reverse('route_detail', args=[created_route.pk]))
        created_route.refresh_from_db()
        self.assertEqual(created_route.name, 'City Loop Express')

        res_delete = self.client.post(reverse('route_delete', args=[created_route.pk]))
        self.assertRedirects(res_delete, reverse('route_list'))
        self.assertFalse(BusRoute.objects.filter(pk=created_route.pk).exists())

    def test_other_operator_cannot_edit_route(self):
        self.client.login(username='op2', password='Password123!')
        response = self.client.get(reverse('route_update', args=[self.route.pk]))
        self.assertRedirects(response, reverse('route_list'))

    def test_pd1_dashboards_and_profile(self):
        self.client.login(username='op1', password='Password123!')
        self.assertEqual(self.client.get(reverse('operator_dashboard')).status_code, 200)
        res_prof = self.client.post(reverse('profile'), {
            'first_name': 'Updated',
            'last_name': 'Operator',
            'email': 'op1@transitgo.test',
            'contact_number': '09171234567',
        })
        self.assertRedirects(res_prof, reverse('profile'))
        self.operator.refresh_from_db()
        self.assertEqual(self.operator.first_name, 'Updated')

    def test_route_rejects_non_positive_prices(self):
        invalid_route = BusRoute(
            route_code='RT-ZERO',
            name='Zero Fare Route',
            origin='Hub A',
            destination='Hub B',
            weekly_price=Decimal('0.00'),
            monthly_price=Decimal('-10.00'),
            yearly_price=Decimal('1000.00'),
            operator=self.operator,
        )
        with self.assertRaises(ValidationError):
            invalid_route.full_clean()


class TransitPassAndNFCValidationTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username='op_main', email='op_main@transitgo.test', password='Password123!'
        )
        UserProfile.objects.create(user=self.operator, role='operator')

        self.commuter1 = User.objects.create_user(
            username='student1', email='student1@transitgo.test', password='Password123!', first_name='Ana', last_name='Cruz'
        )
        UserProfile.objects.create(user=self.commuter1, role='commuter')

        self.commuter2 = User.objects.create_user(
            username='employee2', email='employee2@transitgo.test', password='Password123!', first_name='Ben', last_name='Reyes'
        )
        UserProfile.objects.create(user=self.commuter2, role='commuter')

        self.route1 = BusRoute.objects.create(
            route_code='RT-101',
            name='Campus Express',
            origin='Central Hub',
            destination='State University',
            weekly_price='150.00',
            monthly_price='500.00',
            yearly_price='5000.00',
            operator=self.operator,
        )
        self.route2 = BusRoute.objects.create(
            route_code='RT-202',
            name='IT Park Shuttle',
            origin='South Terminal',
            destination='IT Park',
            weekly_price='180.00',
            monthly_price='600.00',
            yearly_price='6000.00',
            operator=self.operator,
        )

    def test_commuter_pass_crud_and_validation(self):
        self.client.login(username='student1', password='Password123!')
        today = timezone.localdate()

        res_past = self.client.post(reverse('pass_purchase'), {
            'route': self.route1.pk,
            'pass_type': 'weekly',
            'nfc_card_uid': '04:a3:9b:12',
            'start_date': (today - timedelta(days=1)).isoformat(),
            'auto_renew': False,
        })
        self.assertEqual(res_past.status_code, 200)
        self.assertEqual(TransitPass.objects.count(), 0)

        res_buy = self.client.post(reverse('pass_purchase'), {
            'route': self.route1.pk,
            'pass_type': 'monthly',
            'nfc_card_uid': '04:a3:9b:12',
            'start_date': today.isoformat(),
            'auto_renew': True,
        })
        created_pass = TransitPass.objects.get(commuter=self.commuter1)
        self.assertRedirects(res_buy, reverse('pass_detail', args=[created_pass.pk]))
        self.assertTrue(created_pass.pass_id.startswith('TG-'))
        self.assertEqual(created_pass.nfc_card_uid, '04:A3:9B:12')
        self.assertEqual(created_pass.amount_paid, Decimal('500.00'))
        self.assertEqual(created_pass.expiry_date, today + timedelta(days=30))

        res_dup = self.client.post(reverse('pass_purchase'), {
            'route': self.route1.pk,
            'pass_type': 'weekly',
            'nfc_card_uid': '04:A3:9B:99',
            'start_date': today.isoformat(),
        })
        self.assertEqual(res_dup.status_code, 200)
        self.assertEqual(TransitPass.objects.filter(commuter=self.commuter1).count(), 1)

        res_upd = self.client.post(reverse('pass_update', args=[created_pass.pk]), {
            'nfc_card_uid': 'nfc-778899',
            'auto_renew': False,
        })
        self.assertRedirects(res_upd, reverse('pass_detail', args=[created_pass.pk]))
        created_pass.refresh_from_db()
        self.assertEqual(created_pass.nfc_card_uid, 'NFC-778899')
        self.assertFalse(created_pass.auto_renew)

        old_expiry = created_pass.expiry_date
        res_renew = self.client.post(reverse('pass_renew', args=[created_pass.pk]), {
            'pass_type': 'weekly',
            'nfc_card_uid': 'NFC-778899',
        })
        self.assertRedirects(res_renew, reverse('pass_detail', args=[created_pass.pk]))
        created_pass.refresh_from_db()
        self.assertEqual(created_pass.expiry_date, old_expiry + timedelta(days=7))
        self.assertEqual(created_pass.amount_paid, Decimal('650.00'))

        self.client.logout()
        self.client.login(username='op_main', password='Password123!')
        res_del_route = self.client.post(reverse('route_delete', args=[self.route1.pk]))
        self.assertRedirects(res_del_route, reverse('route_detail', args=[self.route1.pk]))
        self.assertTrue(BusRoute.objects.filter(pk=self.route1.pk).exists())

        self.client.logout()
        self.client.login(username='student1', password='Password123!')
        self.client.post(reverse('pass_cancel', args=[created_pass.pk]))
        created_pass.refresh_from_db()
        self.assertEqual(created_pass.status, 'cancelled')

        res_del = self.client.post(reverse('pass_delete', args=[created_pass.pk]))
        self.assertRedirects(res_del, reverse('pass_list'))
        self.assertFalse(TransitPass.objects.filter(pk=created_pass.pk).exists())

    def test_ownership_and_nfc_exclusivity(self):
        today = timezone.localdate()
        pass1 = TransitPass.objects.create(
            commuter=self.commuter1,
            route=self.route1,
            pass_type='weekly',
            nfc_card_uid='NFC-1111',
            amount_paid=Decimal('150.00'),
            start_date=today,
            expiry_date=today + timedelta(days=7),
        )

        self.client.login(username='employee2', password='Password123!')
        res_other = self.client.get(reverse('pass_detail', args=[pass1.pk]))
        self.assertRedirects(res_other, reverse('pass_list'))

        res_nfc_dup = self.client.post(reverse('pass_purchase'), {
            'route': self.route2.pk,
            'pass_type': 'weekly',
            'nfc_card_uid': 'nfc-1111',
            'start_date': today.isoformat(),
        })
        self.assertEqual(res_nfc_dup.status_code, 200)
        self.assertFalse(TransitPass.objects.filter(commuter=self.commuter2).exists())

    def test_operator_nfc_boarding_validation(self):
        today = timezone.localdate()
        active_pass = TransitPass.objects.create(
            commuter=self.commuter1,
            route=self.route1,
            pass_type='weekly',
            nfc_card_uid='NFC-5555',
            amount_paid=Decimal('150.00'),
            start_date=today,
            expiry_date=today + timedelta(days=7),
        )

        self.client.login(username='student1', password='Password123!')
        res_denied = self.client.get(reverse('nfc_validate'))
        self.assertRedirects(res_denied, reverse('dashboard_redirect'), fetch_redirect_response=False)

        self.client.logout()
        self.client.login(username='op_main', password='Password123!')
        res_valid = self.client.post(reverse('nfc_validate'), {
            'route': self.route1.pk,
            'nfc_card_uid': 'nfc-5555',
        })
        self.assertEqual(res_valid.status_code, 302)
        self.assertTrue(BoardingLog.objects.filter(transit_pass=active_pass, route=self.route1, is_valid=True).exists())

        res_follow = self.client.get(res_valid['Location'])
        self.assertEqual(res_follow.status_code, 200)
        self.assertEqual(BoardingLog.objects.count(), 1)

        res_wrong = self.client.post(reverse('nfc_validate'), {
            'route': self.route2.pk,
            'nfc_card_uid': 'NFC-5555',
        })
        self.assertEqual(res_wrong.status_code, 302)
        self.assertTrue(BoardingLog.objects.filter(route=self.route2, nfc_card_uid='NFC-5555', is_valid=False).exists())

        res_unknown = self.client.post(reverse('nfc_validate'), {
            'route': self.route1.pk,
            'nfc_card_uid': 'UNKNOWN-999',
        })
        self.assertEqual(res_unknown.status_code, 302)
        self.assertTrue(BoardingLog.objects.filter(nfc_card_uid='UNKNOWN-999', is_valid=False).exists())

    def test_atomic_rollback_on_renewal_failure(self):
        today = timezone.localdate()
        transit_pass = TransitPass.objects.create(
            commuter=self.commuter1,
            route=self.route1,
            pass_type='weekly',
            nfc_card_uid='NFC-ATOMIC',
            amount_paid=Decimal('150.00'),
            start_date=today,
            expiry_date=today + timedelta(days=7),
        )
        self.client.login(username='student1', password='Password123!')

        with patch.object(TransitPass, 'save', side_effect=RuntimeError('Simulated DB failure')):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse('pass_renew', args=[transit_pass.pk]), {
                    'pass_type': 'weekly',
                    'nfc_card_uid': 'NFC-ATOMIC',
                })

        transit_pass.refresh_from_db()
        self.assertEqual(transit_pass.amount_paid, Decimal('150.00'))
        self.assertEqual(transit_pass.expiry_date, today + timedelta(days=7))


@override_settings(DEBUG=False)
class CustomErrorTemplateTests(TestCase):
    def test_custom_404_page_rendered(self):
        response = self.client.get('/nonexistent-transitgo-page/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, '404', status_code=404)

    def test_custom_500_page_rendered(self):
        operator = User.objects.create_user(
            username='err_op', email='err_op@transitgo.test', password='Password123!'
        )
        UserProfile.objects.create(user=operator, role='operator')
        client = self.client.__class__(raise_request_exception=False)
        client.login(username='err_op', password='Password123!')

        with patch('passes.models.BusRoute.objects.filter', side_effect=RuntimeError('Forced 500 error')):
            response = client.get(reverse('route_list'))

        self.assertEqual(response.status_code, 500)
        self.assertContains(response, '500', status_code=500)

    def test_whitenoise_and_static_root_configured(self):
        from django.conf import settings
        self.assertIn('whitenoise.middleware.WhiteNoiseMiddleware', settings.MIDDLEWARE)
        self.assertTrue(settings.STATIC_ROOT)
        self.assertEqual(settings.SECURE_PROXY_SSL_HEADER, ('HTTP_X_FORWARDED_PROTO', 'https'))

    def test_register_strong_password_and_flexible_login(self):
        strong_pw = 'Kx9!mP2#qW7&zR'
        res_reg = self.client.post(reverse('register'), {
            'first_name': 'Jane',
            'last_name': 'Doe',
            'username': 'JaneDoe99',
            'email': 'janedoe99@transitgo.test',
            'role': 'commuter',
            'contact_number': '09170001111',
            'password1': strong_pw,
            'password2': strong_pw,
        })
        self.assertRedirects(res_reg, reverse('login'))

        # Login with case-insensitive username
        res_user = self.client.post(reverse('login'), {
            'username': 'janedoe99',
            'password': strong_pw,
        })
        self.assertRedirects(res_user, reverse('dashboard_redirect'), fetch_redirect_response=False)
        self.client.logout()

        # Login with email
        res_email = self.client.post(reverse('login'), {
            'username': 'janedoe99@transitgo.test',
            'password': strong_pw,
        })
        self.assertRedirects(res_email, reverse('dashboard_redirect'), fetch_redirect_response=False)