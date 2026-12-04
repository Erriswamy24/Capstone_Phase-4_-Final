from django.db.models import Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
    devices = Device.objects.all()
    return render(request, 'devices/dashboard.html', {
        'total': devices.count(),
        'online': devices.filter(status=Device.Status.ONLINE).count(),
        'offline': devices.filter(status=Device.Status.OFFLINE).count(),
        'locations': devices.values('location').distinct().count(),
    })


def device_list(request):
    search = request.GET.get('search', '').strip()
    device_type = request.GET.get('device_type', '')
    status = request.GET.get('status', '')
    devices = Device.objects.order_by('device_id')
    if search:
        devices = devices.filter(
            Q(device_name__icontains=search) | Q(device_id__icontains=search)
            | Q(ip_address__icontains=search) | Q(location__icontains=search)
        )
    if device_type:
        devices = devices.filter(device_type=device_type)
    if status:
        devices = devices.filter(status=status)
    return render(request, 'devices/device_list.html', {
        'devices': devices, 'search': search, 'selected_type': device_type,
        'selected_status': status, 'types': Device.DeviceType.choices,
        'statuses': Device.Status.choices,
    })
