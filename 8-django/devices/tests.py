from io import StringIO

from django.contrib import admin
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Device


class DeviceTests(TestCase):
    def make_device(self, **overrides):
        values = {
            'device_id': 'RTR-001', 'device_name': 'Core Router',
            'device_type': 'router', 'ip_address': '192.168.1.1', 'location': 'Chennai',
        }
        values.update(overrides)
        return Device.objects.create(**values)

    def test_model_and_admin(self):
        device = self.make_device()
        self.assertEqual(device.status, 'online')
        self.assertEqual(str(device), 'RTR-001 - Core Router')
        self.assertIn(Device, admin.site._registry)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_device()

    def test_dashboard_and_inventory_filters(self):
        self.make_device()
        self.make_device(device_id='SW-001', device_name='Branch Switch', device_type='switch',
                         ip_address='10.1.1.1', status='offline', location='Mumbai')
        response = self.client.get(reverse('dashboard'))
        self.assertEqual((response.context['total'], response.context['online'],
                          response.context['offline'], response.context['locations']), (2, 1, 1, 2))
        self.assertContains(response, reverse('admin:devices_device_add'))
        response = self.client.get(reverse('device_list'), {
            'search': 'chennai', 'device_type': 'router', 'status': 'online',
        })
        self.assertContains(response, 'Core Router')
        self.assertNotContains(response, 'Branch Switch')
        self.assertContains(self.client.get(reverse('device_list'), {'search': 'no-match'}), 'No devices found.')

    def test_empty_dashboard(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual((response.context['total'], response.context['locations']), (0, 0))
        self.assertContains(self.client.get(reverse('device_list')), 'No devices found.')

    def test_seed_is_idempotent_and_preserves_existing(self):
        self.make_device(device_name='Learner device')
        output = StringIO()
        call_command('seed_devices', stdout=output)
        self.assertIn('Created: 14; existing: 1', output.getvalue())
        output = StringIO()
        call_command('seed_devices', stdout=output)
        self.assertIn('Created: 0; existing: 15', output.getvalue())
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.get(device_id='RTR-001').device_name, 'Learner device')

    def test_seed_fresh_counts(self):
        call_command('seed_devices', stdout=StringIO())
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status='online').count(), 11)
        self.assertEqual(Device.objects.filter(status='offline').count(), 4)
        self.assertEqual(Device.objects.values('location').distinct().count(), 5)
