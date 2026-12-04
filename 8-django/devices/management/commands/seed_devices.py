from django.core.management.base import BaseCommand

from devices.models import Device


class Command(BaseCommand):
    help = 'Add 15 demonstration devices without modifying existing records.'

    def handle(self, *args, **options):
        created_count = 0
        locations = ('Chennai', 'Bengaluru', 'Hyderabad', 'Coimbatore', 'Mumbai')
        types = (('RTR', 'router'), ('SW', 'switch'), ('SRV', 'server'))
        for type_index, (prefix, device_type) in enumerate(types):
            for index, location in enumerate(locations, start=1):
                number = type_index * 5 + index
                _, created = Device.objects.get_or_create(
                    device_id=f'{prefix}-{index:03}',
                    defaults={
                        'device_name': f'{location}-{device_type.title()}-{index:02}',
                        'device_type': device_type,
                        'ip_address': f'192.168.{type_index + 10}.{index}',
                        'status': 'offline' if number in (2, 5, 8, 13) else 'online',
                        'location': location,
                    },
                )
                created_count += int(created)
        self.stdout.write(
            f'Created: {created_count}; existing: {15 - created_count}; '
            f'current total: {Device.objects.count()}'
        )
