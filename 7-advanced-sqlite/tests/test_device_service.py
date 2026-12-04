from datetime import timezone

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def setup_service():
    repository = InMemoryDeviceRepository()
    return DeviceService(repository), repository


def make_device(status="online"):
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status=status,
    )


def test_registration_and_duplicate(setup_service):
    service, _ = setup_service
    registered = service.register(make_device())
    assert registered.status == "online"
    assert service.get("RTR-101") == registered
    assert service.list() == [registered]
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_missing_device(setup_service):
    service, _ = setup_service
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_initial_offline_registration_does_not_alert(setup_service):
    service, repository = setup_service
    service.register(make_device("offline"))
    assert repository.list_alerts() == []


def test_offline_transition_and_repeated_update(setup_service):
    service, repository = setup_service
    service.register(make_device())
    assert service.update_status("RTR-101", "offline").status == "offline"
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert "offline" in alerts[0].message
    assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)
    service.update_status("RTR-101", "offline")
    assert len(repository.list_alerts()) == 1
    service.update_status("RTR-101", "online")
    service.update_status("RTR-101", "offline")
    assert len(repository.list_alerts()) == 2


def test_repository_returns_independent_copies(setup_service):
    service, repository = setup_service
    registered = service.register(make_device())
    registered.status = "offline"
    service.get("RTR-101").status = "offline"
    service.list()[0].status = "offline"
    assert service.get("RTR-101").status == "online"
    service.update_status("RTR-101", "offline")
    repository.list_alerts()[0].message = "changed"
    assert repository.list_alerts()[0].message != "changed"


def test_device_summary(setup_service):
    service, _ = setup_service
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }
    service.register(make_device())
    service.register(make_device().model_copy(update={"device_id": "SW-102", "device_type": "switch"}))
    service.register(make_device().model_copy(update={"device_id": "RTR-103", "status": "offline"}))
    assert service.get_device_summary().model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }
