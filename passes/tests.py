from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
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

        # Past start date is rejected
        res_past = self.client.post(reverse('pass_purchase'), {
            'route': self.route1.pk,
            'pass_type': 'weekly',
            'nfc_card_uid': '04:a3:9b:12',
            'start_date': (today - timedelta(days=1)).isoformat(),
            'auto_renew': False,
        })
        self.assertEqual(res_past.status_code, 200)
        self.assertEqual(TransitPass.objects.count(), 0)

        # Valid monthly pass purchase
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

        # Duplicate active pass on same route is blocked
        res_dup = self.client.post(reverse('pass_purchase'), {
            'route': self.route1.pk,
            'pass_type': 'weekly',
            'nfc_card_uid': '04:A3:9B:99',
            'start_date': today.isoformat(),
        })
        self.assertEqual(res_dup.status_code, 200)
        self.assertEqual(TransitPass.objects.filter(commuter=self.commuter1).count(), 1)

        # Update NFC UID
        res_upd = self.client.post(reverse('pass_update', args=[created_pass.pk]), {
            'nfc_card_uid': 'nfc-778899',
            'auto_renew': False,
        })
        self.assertRedirects(res_upd, reverse('pass_detail', args=[created_pass.pk]))
        created_pass.refresh_from_db()
        self.assertEqual(created_pass.nfc_card_uid, 'NFC-778899')
        self.assertFalse(created_pass.auto_renew)

        # Renew pass (+7 days)
        old_expiry = created_pass.expiry_date
        res_renew = self.client.post(reverse('pass_renew', args=[created_pass.pk]), {
            'pass_type': 'weekly',
            'nfc_card_uid': 'NFC-778899',
        })
        self.assertRedirects(res_renew, reverse('pass_detail', args=[created_pass.pk]))
        created_pass.refresh_from_db()
        self.assertEqual(created_pass.expiry_date, old_expiry + timedelta(days=7))
        self.assertEqual(created_pass.amount_paid, Decimal('650.00'))

        # Protected route delete fails gracefully while pass exists
        self.client.logout()
        self.client.login(username='op_main', password='Password123!')
        res_del_route = self.client.post(reverse('route_delete', args=[self.route1.pk]))
        self.assertRedirects(res_del_route, reverse('route_detail', args=[self.route1.pk]))
        self.assertTrue(BusRoute.objects.filter(pk=self.route1.pk).exists())

        # Commuter cancels & deletes pass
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
        # Commuter 2 cannot access commuter 1's pass
        res_other = self.client.get(reverse('pass_detail', args=[pass1.pk]))
        self.assertRedirects(res_other, reverse('pass_list'))

        # Commuter 2 cannot bind NFC-1111 while commuter 1's pass is active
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

        # Commuter cannot access NFC validator
        self.client.login(username='student1', password='Password123!')
        res_denied = self.client.get(reverse('nfc_validate'))
        self.assertRedirects(res_denied, reverse('dashboard_redirect'), fetch_redirect_response=False)

        # Operator validates on correct route -> VALID
        self.client.logout()
        self.client.login(username='op_main', password='Password123!')
        res_valid = self.client.post(reverse('nfc_validate'), {
            'route': self.route1.pk,
            'nfc_card_uid': 'nfc-5555',
        })
        self.assertEqual(res_valid.status_code, 200)
        self.assertTrue(BoardingLog.objects.filter(transit_pass=active_pass, route=self.route1, is_valid=True).exists())

        # Operator validates on wrong route -> DENIED
        self.client.post(reverse('nfc_validate'), {
            'route': self.route2.pk,
            'nfc_card_uid': 'NFC-5555',
        })
        self.assertTrue(BoardingLog.objects.filter(route=self.route2, nfc_card_uid='NFC-5555', is_valid=False).exists())

        # Unknown NFC card -> DENIED
        self.client.post(reverse('nfc_validate'), {
            'route': self.route1.pk,
            'nfc_card_uid': 'UNKNOWN-999',
        })
        self.assertTrue(BoardingLog.objects.filter(nfc_card_uid='UNKNOWN-999', is_valid=False).exists())
