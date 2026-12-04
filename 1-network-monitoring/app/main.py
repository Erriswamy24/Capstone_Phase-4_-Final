from fastapi import FastAPI

from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import router
from app.services.device_service import DeviceService


app = FastAPI(title="NetPulse")
app.state.device_repository = InMemoryDeviceRepository()
app.state.device_service = DeviceService(app.state.device_repository)
app.include_router(router)
