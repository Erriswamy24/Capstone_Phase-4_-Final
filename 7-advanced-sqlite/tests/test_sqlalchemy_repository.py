from datetime import timezone

import pytest

from app.db.database import get_session
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


def device():
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_persistence_and_business_rules_across_sessions(db_session_factory):
    with db_session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.register(device()).status == "online"
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(device())
        with pytest.raises(DeviceNotFoundError):
            service.update_status("missing", "offline")

    with db_session_factory.begin() as session:
        repository = SQLAlchemyDeviceRepository(session)
        service = DeviceService(repository)
        assert service.get("RTR-101").status == "online"
        assert service.get_device_summary().total_devices == 1
        service.update_status("RTR-101", "offline")
        service.update_status("RTR-101", "offline")

    with db_session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.get_device("RTR-101").status == "offline"
        alerts = repository.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == "RTR-101"
        assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)


def test_status_and_alert_roll_back_together(db_session_factory):
    with db_session_factory.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device())

    dependency = get_session()
    session = next(dependency)
    DeviceService(SQLAlchemyDeviceRepository(session)).update_status("RTR-101", "offline")
    session.flush()
    with pytest.raises(RuntimeError, match="simulated failure"):
        dependency.throw(RuntimeError("simulated failure"))

    with db_session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.get_device("RTR-101").status == "online"
        assert repository.list_alerts() == []
