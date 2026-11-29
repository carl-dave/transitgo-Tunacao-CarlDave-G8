from datetime import time
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from .models import BusRoute, RouteSchedule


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
        self.assertRedirects(response, reverse('route_list'))
        self.assertFalse(BusRoute.objects.filter(route_code='RT-202').exists())

    def test_operator_crud_route_and_schedule(self):
        self.client.login(username='op1', password='Password123!')

        # Create route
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

        # Create schedule
        res_sched = self.client.post(reverse('schedule_create', args=[created_route.pk]), {
            'departure_time': '07:30',
            'days_of_week': 'Mon - Fri',
            'bus_label': 'Bus 202 - Aircon',
        })
        self.assertRedirects(res_sched, reverse('route_detail', args=[created_route.pk]))
        self.assertEqual(RouteSchedule.objects.filter(route=created_route).count(), 1)

        # Update route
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

        # Delete route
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
