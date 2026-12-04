import io
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.models import DeviceRow
from app.main import app
from app.logging_config import configure_logging


@pytest.fixture
def client(db_session_factory, admin_headers):
    with TestClient(app, headers=admin_headers) as client:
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


@pytest.fixture
def captured_logs():
    configure_logging()
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    logger = logging.getLogger("netpulse")
    logger.addHandler(handler)
    try:
        yield stream
    finally:
        logger.removeHandler(handler)
        handler.close()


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
        ("name", "   "),
        ("device_id", ""),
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
        ("/analytics/devices", "get"),
        ("/auth/login", "post"),
        ("/auth/me", "get"),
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


def test_list_filters_and_pagination(client, db_session_factory):
    with db_session_factory.begin() as session:
        for number in reversed(range(60)):
            session.add(DeviceRow(
                device_id=f"ID-{number:03}",
                name=f"{'Cisco' if number < 3 else 'Device'} {number}",
                device_type="router" if number % 2 == 0 else "switch",
                ip_address=f"192.168.1.{number + 1}",
                status="offline" if number % 3 == 0 else "online",
            ))
    response = client.get("/devices", headers={"X-Request-ID": "filter-test"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "filter-test"
    assert [row["device_id"] for row in response.json()] == [
        f"ID-{number:03}" for number in range(60)
    ]
    assert [row["device_id"] for row in client.get(
        "/devices", params={"status": "offline", "device_type": "router", "search": "cIsCo"}
    ).json()] == ["ID-000"]
    assert [row["device_id"] for row in client.get(
        "/devices", params={"limit": 5, "offset": 5}
    ).json()] == [f"ID-{number:03}" for number in range(5, 10)]
    assert len(client.get("/devices", params={"offset": 1}).json()) == 50
    assert len(client.get("/devices", params={"limit": 100}).json()) == 60
    assert client.get("/devices", params={"search": "no match"}).json() == []


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"offset": -1},
    {"status": "unknown"}, {"device_type": "printer"},
])
def test_invalid_list_parameters(client, params):
    assert client.get("/devices", params=params).status_code == 422


def test_commit_failure_returns_error_and_rolls_back(
    captured_logs, db_session_factory, monkeypatch, device, admin_headers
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
    with TestClient(app, raise_server_exceptions=False, headers=admin_headers) as client:
        response = client.post(
            "/devices", json=device, headers={"X-Request-ID": "commit-failure"}
        )
        assert response.status_code == 500
        assert response.headers["X-Request-ID"] == "commit-failure"
    output = captured_logs.getvalue()
    assert "simulated commit failure" not in output
    events = json_events(output)
    failures = [event for event in events if event["event"] == "request_failed"]
    assert len(failures) == 1
    assert failures[0]["request_id"] == "commit-failure"
    assert failures[0]["stack_trace"]
    completed = [event for event in events if event["event"] == "request_completed"]
    assert len(completed) == 1 and completed[0]["status_code"] == 500
    with db_session_factory() as session:
        assert session.get(DeviceRow, "RTR-101") is None


def json_events(output):
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")]


def read_events(stream):
    output = stream.getvalue()
    stream.seek(0)
    stream.truncate()
    return json_events(output)


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Request-ID": "bad.value"}, {"X-Request-ID": "a" * 65}],
)
def test_generated_request_id(client, headers, captured_logs):
    response = client.get("/health?token=DEMO-DO-NOT-USE", headers=headers)
    request_id = response.headers["X-Request-ID"]
    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    events = read_events(captured_logs)
    completion = [event for event in events if event["event"] == "request_completed"]
    assert len(completion) == 1
    assert completion[0]["request_id"] == request_id
    assert completion[0]["path"] == "/health"
    assert "DEMO-DO-NOT-USE" not in json.dumps(events)


def test_correlated_business_events_and_errors(client, device, captured_logs):
    response = client.post(
        "/devices", json=device, headers={"X-Request-ID": "register-101"}
    )
    assert response.status_code == 201
    assert response.headers["X-Request-ID"] == "register-101"
    registration_events = read_events(captured_logs)
    assert {event["event"] for event in registration_events} == {
        "device_registration_requested", "device_registered", "request_completed"
    }
    assert all(event["request_id"] == "register-101" for event in registration_events)

    response = client.patch(
        "/devices/RTR-101/status",
        json={"status": "offline"},
        headers={"X-Request-ID": "lab-trace-401"},
    )
    assert response.headers["X-Request-ID"] == "lab-trace-401"
    events = read_events(captured_logs)
    assert {event["event"] for event in events} == {
        "device_status_changed", "offline_alert_created", "request_completed"
    }
    assert all(event["request_id"] == "lab-trace-401" for event in events)
    assert all(event["level"] == "info" and event["timestamp"] for event in events)
    completed = next(event for event in events if event["event"] == "request_completed")
    assert completed["path"] == "/devices/{device_id}/status"
    assert completed["status_code"] == 200 and completed["duration_ms"] >= 0

    client.patch("/devices/RTR-101/status", json={"status": "offline"})
    assert len(client.get("/alerts").json()) == 1
    repeat_events = read_events(captured_logs)
    assert not any(event["event"] == "offline_alert_created" for event in repeat_events)

    missing = client.get("/devices/unknown-404", headers={"X-Request-ID": "missing-1"})
    assert missing.status_code == 404
    events = read_events(captured_logs)
    warnings = [event for event in events if event["level"] == "warning"]
    assert len(warnings) == 1
    assert warnings[0]["device_id"] == "unknown-404"
    assert warnings[0]["error_type"] == "DeviceNotFoundError"
    assert warnings[0]["request_id"] == "missing-1"
    assert len([event for event in events if event["event"] == "request_completed"]) == 1


def test_error_logs_are_safe_and_request_context_is_isolated(client, device, captured_logs):
    assert client.post("/devices", json=device).status_code == 201
    read_events(captured_logs)
    assert client.post("/devices", json=device).status_code == 409
    warnings = [event for event in read_events(captured_logs) if event["level"] == "warning"]
    assert len(warnings) == 1
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["device_id"] == "RTR-101"

    def request(request_id):
        return client.get(
            "/devices/unsafe.identifier",
            headers={"X-Request-ID": request_id},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(request, ["trace-one", "trace-two"]))
    assert [response.status_code for response in responses] == [404, 404]
    assert [response.headers["X-Request-ID"] for response in responses] == [
        "trace-one", "trace-two"
    ]
    events = read_events(captured_logs)
    warnings = [event for event in events if event["level"] == "warning"]
    assert {event["request_id"] for event in warnings} == {"trace-one", "trace-two"}
    assert all(event["device_id"] == "[redacted]" for event in warnings)
    assert "unsafe.identifier" not in json.dumps(events)
    completions = [event for event in events if event["event"] == "request_completed"]
    assert {event["request_id"] for event in completions} == {"trace-one", "trace-two"}


def test_sensitive_fields_are_redacted(client, captured_logs):
    structlog.get_logger("netpulse").info(
        "redaction_demo",
        token="DEMO-DO-NOT-USE",
        PASSWORD="fake",
        API_KEY="fake",
        authorization="fake",
        Secret="fake",
        device_id="RTR-TEST",
    )
    output = captured_logs.getvalue()
    assert "DEMO-DO-NOT-USE" not in output
    event = json_events(output)[0]
    assert all(event[key] == "***" for key in ("token", "PASSWORD", "API_KEY", "authorization", "Secret"))
    assert event["device_id"] == "RTR-TEST"
