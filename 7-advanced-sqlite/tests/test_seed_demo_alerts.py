from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.db.models import AlertRow, DeviceRow
from scripts.seed_demo_alerts import MARKERS, seed_alerts


def test_demo_alerts_are_repeatable_and_cleanup_is_limited(db_session_factory):
    with db_session_factory.begin() as session:
        session.add_all([
            DeviceRow(device_id="a", name="A", device_type="router", ip_address="10.0.0.1", status="online"),
            DeviceRow(device_id="b", name="B", device_type="switch", ip_address="10.0.0.2", status="offline"),
            AlertRow(device_id="a", message="original", timestamp=datetime.now(timezone.utc)),
        ])
    with db_session_factory.begin() as session:
        assert seed_alerts(session) == (4, 0)
    with db_session_factory.begin() as session:
        assert seed_alerts(session) == (0, 4)
        alerts = session.scalars(select(AlertRow)).all()
        assert len(alerts) == 5
        assert sum(alert.device_id == "a" for alert in alerts) == 3
        session.execute(delete(AlertRow).where(AlertRow.message.in_(MARKERS)))
    with db_session_factory() as session:
        assert [row.message for row in session.scalars(select(AlertRow))] == ["original"]
        assert session.get(DeviceRow, "a").status == "online"
        assert session.get(DeviceRow, "b").status == "offline"
