from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
import structlog

from app.auth import get_current_user, require_admin
from app.db.dependencies import get_device_service, get_repository
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    DeviceStatus,
    DeviceType,
    ProbeResponse,
    StatusUpdate,
)
from app.services.probe import ProbeResult, simulate_device_probe
from app.repositories.contracts import DeviceRepository
from app.services.device_service import DeviceService


router = APIRouter()
logger = structlog.get_logger("netpulse")


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
    dependencies=[Depends(require_admin)],
)
def register_device(
    device: DeviceCreate,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    logger.info("device_registration_requested", device_id=safe_device_id(device.device_id))
    return service.register(device)


@router.get("/devices", response_model=list[DeviceResponse], dependencies=[Depends(get_current_user)])
def list_devices(
    service: Annotated[DeviceService, Depends(get_device_service)],
    status: DeviceStatus | None = None,
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
) -> list[DeviceResponse]:
    return service.list(status, device_type, search, limit, offset)


@router.get("/devices/summary", response_model=DeviceSummary, dependencies=[Depends(get_current_user)])
def device_summary(
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceSummary:
    return service.get_device_summary()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(get_current_user)],
)
def get_device(
    device_id: str,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    return service.get(device_id)


def require_device(
    device_id: str,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> None:
    service.get(device_id)


@router.get(
    "/devices/{device_id}/probe",
    response_model=ProbeResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(get_current_user)],
)
async def probe_device(
    device_id: str, _: Annotated[None, Depends(require_device)]
) -> ProbeResult:
    return await simulate_device_probe(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(require_admin)],
)
def update_device_status(
    device_id: str,
    update: StatusUpdate,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    return service.update_status(device_id, update.status)


@router.get("/alerts", response_model=list[AlertResponse], dependencies=[Depends(get_current_user)])
def list_alerts(
    repository: Annotated[DeviceRepository, Depends(get_repository)],
) -> list[AlertResponse]:
    return repository.list_alerts()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
