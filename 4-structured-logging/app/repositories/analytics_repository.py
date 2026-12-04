from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow


def device_analytics(session: Session) -> dict:
    totals = session.execute(select(
        func.count(DeviceRow.device_id),
        func.count(case((DeviceRow.status == "online", 1))),
        func.count(case((DeviceRow.status == "offline", 1))),
    )).one()
    grouped = session.execute(
        select(DeviceRow.device_type, DeviceRow.status, func.count(DeviceRow.device_id))
        .where(and_(
            or_(DeviceRow.status == "online", DeviceRow.status == "offline"),
            or_(DeviceRow.device_type == "router", DeviceRow.device_type == "switch", DeviceRow.device_type == "server"),
        ))
        .group_by(DeviceRow.device_type, DeviceRow.status)
        .order_by(DeviceRow.device_type, DeviceRow.status)
    ).all()
    counts = session.execute(
        select(DeviceRow.device_id, DeviceRow.name, func.count(AlertRow.id).label("alert_count"))
        .outerjoin(AlertRow, DeviceRow.device_id == AlertRow.device_id)
        .group_by(DeviceRow.device_id, DeviceRow.name)
        .order_by(DeviceRow.device_id)
    ).all()
    repeated = session.execute(
        select(DeviceRow.device_id, DeviceRow.name, func.count(AlertRow.id).label("alert_count"))
        .join(AlertRow, DeviceRow.device_id == AlertRow.device_id)
        .group_by(DeviceRow.device_id, DeviceRow.name)
        .having(func.count(AlertRow.id) > 1)
        .order_by(func.count(AlertRow.id).desc(), DeviceRow.device_id)
    ).all()
    ranked = select(
        AlertRow.id, AlertRow.device_id, AlertRow.message, AlertRow.timestamp,
        func.row_number().over(
            partition_by=AlertRow.device_id,
            order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
        ).label("rank"),
    ).subquery()
    latest = session.execute(
        select(ranked.c.id, ranked.c.device_id, DeviceRow.name, ranked.c.message, ranked.c.timestamp)
        .outerjoin(DeviceRow, DeviceRow.device_id == ranked.c.device_id)
        .where(ranked.c.rank == 1)
        .order_by(ranked.c.timestamp.desc(), ranked.c.id.desc())
    ).all()
    return {
        "total_devices": totals[0],
        "online_devices": totals[1],
        "offline_devices": totals[2],
        "by_type_status": [
            {"device_type": kind, "status": status, "count": count}
            for kind, status, count in grouped
        ],
        "total_alerts": session.scalar(select(func.count(AlertRow.id))),
        "alert_counts": [
            {"device_id": device_id, "name": name, "alert_count": count}
            for device_id, name, count in counts
        ],
        "repeated_alert_devices": [
            {"device_id": device_id, "name": name, "alert_count": count}
            for device_id, name, count in repeated
        ],
        "latest_alerts": [
            {
                "id": alert_id,
                "device_id": device_id,
                "name": name,
                "message": message,
                "timestamp": timestamp.replace(tzinfo=timezone.utc) if timestamp.tzinfo is None else timestamp,
            }
            for alert_id, device_id, name, message, timestamp in latest
        ],
    }
