import structlog

from app.events import create_offline_alert
from app.logging_config import safe_device_id
from app.models import DeviceCreate, DeviceResponse, DeviceStatus, DeviceSummary, DeviceType
from app.repositories.contracts import DeviceRepository


logger = structlog.get_logger("netpulse")

DEFAULT_PAGE_SIZE = 50


class DeviceAlreadyExistsError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} already exists.")


class DeviceNotFoundError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} not found.")


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        stored = DeviceResponse(**device.model_dump())
        self._repository.add_device(stored)
        logger.info("device_registered", device_id=safe_device_id(device.device_id))
        return stored.model_copy(deep=True)

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = self._repository.list_devices()
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [device for device in devices if device.device_type == device_type]
        if search:
            term = search.casefold()
            devices = [
                device for device in devices
                if any(term in value.casefold() for value in (device.device_id, device.name, device.ip_address))
            ]
        devices.sort(key=lambda device: device.device_id)
        if limit is None and offset is None:
            return devices
        start = offset or 0
        size = limit if limit is not None else DEFAULT_PAGE_SIZE
        return devices[start:start + size]

    def get_device_summary(self) -> DeviceSummary:
        devices = self._repository.list_devices()
        counts = {"online": 0, "offline": 0}
        device_types = set()
        for device in devices:
            counts[device.status] += 1
            device_types.add(device.device_type)
        return DeviceSummary(
            total_devices=len(devices),
            online_count=counts["online"],
            offline_count=counts["offline"],
            device_types=sorted(device_types),
        )

    def get(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        previous = self.get(device_id)
        updated = self._repository.update_status(device_id, status)
        if previous.status != status:
            logger.info("device_status_changed", device_id=safe_device_id(device_id))
        if previous.status == "online" and status == "offline":
            create_offline_alert(self._repository, device_id)
            logger.info("offline_alert_created", device_id=safe_device_id(device_id))
        return updated
