import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.models import DeviceRow
from app.main import app


@pytest.fixture
def client(db_session_factory):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def device():
    return {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }


def test_api_walkthrough(client, device):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.post("/devices", json=device).status_code == 409
    assert client.get("/devices").json() == [device]
    assert client.get("/devices/RTR-101").json() == device
    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ip_address", "2001:db8::1"),
        ("ip_address", "999.1.1.1"),
        ("device_type", "printer"),
        ("status", "unknown"),
    ],
)
def test_invalid_device_fields(client, device, field, value):
    device[field] = value
    assert client.post("/devices", json=device).status_code == 422


def test_invalid_status_and_openapi(client, device):
    assert client.post("/devices", json=device).status_code == 201
    assert client.patch("/devices/RTR-101/status", json={"status": "unknown"}).status_code == 422
    paths = client.get("/openapi.json").json()["paths"]
    assert {(path, method) for path, operations in paths.items() for method in operations} == {
        ("/devices", "post"),
        ("/devices", "get"),
        ("/devices/summary", "get"),
        ("/devices/{device_id}", "get"),
        ("/devices/{device_id}/probe", "get"),
        ("/devices/{device_id}/status", "patch"),
        ("/alerts", "get"),
        ("/health", "get"),
    }
    assert "409" in paths["/devices"]["post"]["responses"]
    assert "404" in paths["/devices/{device_id}"]["get"]["responses"]
    assert "404" in paths["/devices/{device_id}/status"]["patch"]["responses"]
    assert "404" in paths["/devices/{device_id}/probe"]["get"]["responses"]
    assert client.get("/docs").status_code == 200


def test_summary_and_probe_do_not_change_state(client, device):
    assert client.get("/devices/summary").json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }
    assert client.post("/devices", json=device).status_code == 201
    switch = {**device, "device_id": "SW-102", "device_type": "switch"}
    assert client.post("/devices", json=switch).status_code == 201
    assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 200
    assert client.get("/devices/summary").json() == {
        "total_devices": 2,
        "online_count": 1,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }
    before = client.get("/alerts").json()
    assert client.get("/devices/RTR-101/probe").json() == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
    assert client.get("/devices/RTR-101").json()["status"] == "offline"
    assert client.get("/alerts").json() == before
    assert client.get("/devices/missing/probe").status_code == 404


def test_commit_failure_returns_error_and_rolls_back(
    db_session_factory, monkeypatch, device
):
    class FailingCommitSession(Session):
        def commit(self):
            self.flush()
            raise RuntimeError("simulated commit failure")

    monkeypatch.setattr(
        database,
        "SessionLocal",
        sessionmaker(bind=database.engine, class_=FailingCommitSession),
    )
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.post("/devices", json=device).status_code == 500
    with db_session_factory() as session:
        assert session.get(DeviceRow, "RTR-101") is None
