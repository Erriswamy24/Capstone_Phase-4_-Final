from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.db.models import AlertRow, DeviceRow
from app.main import app


def test_analytics_empty(db_session_factory, admin_headers):
    with TestClient(app, headers=admin_headers) as client:
        response = client.get("/analytics/devices")
    assert response.status_code == 200
    assert response.json() == {
        "total_devices": 0, "online_devices": 0, "offline_devices": 0,
        "by_type_status": [], "total_alerts": 0, "alert_counts": [],
        "repeated_alert_devices": [], "latest_alerts": [],
    }


def test_analytics_grouping_joins_and_latest(db_session_factory, admin_headers):
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with db_session_factory.begin() as session:
        session.add_all([
            DeviceRow(device_id="a", name="A", device_type="router", ip_address="10.0.0.1", status="online"),
            DeviceRow(device_id="b", name="B", device_type="router", ip_address="10.0.0.2", status="offline"),
            DeviceRow(device_id="c", name="C", device_type="switch", ip_address="10.0.0.3", status="online"),
            AlertRow(device_id="a", message="old", timestamp=timestamp),
            AlertRow(device_id="a", message="new", timestamp=timestamp),
            AlertRow(device_id="b", message="only", timestamp=timestamp),
        ])
    with TestClient(app, headers=admin_headers) as client:
        response = client.get("/analytics/devices", headers={"X-Request-ID": "analytics-test"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "analytics-test"
    data = response.json()
    assert (data["total_devices"], data["online_devices"], data["offline_devices"], data["total_alerts"]) == (3, 2, 1, 3)
    assert data["by_type_status"] == [
        {"device_type": "router", "status": "offline", "count": 1},
        {"device_type": "router", "status": "online", "count": 1},
        {"device_type": "switch", "status": "online", "count": 1},
    ]
    assert [item["alert_count"] for item in data["alert_counts"]] == [2, 1, 0]
    assert data["repeated_alert_devices"] == [{"device_id": "a", "name": "A", "alert_count": 2}]
    assert {item["device_id"]: item["message"] for item in data["latest_alerts"]} == {"a": "new", "b": "only"}
