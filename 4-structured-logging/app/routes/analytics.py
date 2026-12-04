from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db.database import get_session
from app.models import DeviceAnalytics
from app.repositories.analytics_repository import device_analytics


router = APIRouter()


@router.get("/analytics/devices", response_model=DeviceAnalytics, dependencies=[Depends(get_current_user)])
def get_device_analytics(
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> dict:
    return device_analytics(session)
