from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.models import UserRow
from app.main import app
from app.security import create_access_token, hash_password, verify_password
from scripts.seed_users import seed_users


@pytest.fixture
def auth_client(db_session_factory):
    with db_session_factory.begin() as session:
        seed_users(session, "admin-test-password", "viewer-test-password")
    with TestClient(app) as client:
        yield client


def login(client, username, password):
    return client.post("/auth/login", json={"username": username, "password": password})


def test_login_profile_and_permissions(auth_client):
    client = auth_client
    assert client.get("/health").status_code == 200
    missing = client.get("/devices")
    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    assert login(client, "unknown", "bad").status_code == 401
    assert login(client, "admin", "bad").status_code == 401
    admin = login(client, "admin", "admin-test-password")
    assert admin.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin.json()['access_token']}"}
    profile = client.get("/auth/me", headers=admin_headers)
    assert profile.json() == {"username": "admin", "role": "admin", "is_active": True}
    device = {"device_id": "test", "name": "Test", "device_type": "router", "ip_address": "10.0.0.1"}
    assert client.post("/devices", json=device, headers=admin_headers).status_code == 201
    assert client.patch("/devices/test/status", json={"status": "offline"}, headers=admin_headers).status_code == 200
    viewer = login(client, "viewer", "viewer-test-password")
    viewer_headers = {"Authorization": f"Bearer {viewer.json()['access_token']}"}
    for path in ("/devices", "/devices/test", "/devices/test/probe", "/alerts", "/analytics/devices"):
        assert client.get(path, headers=viewer_headers).status_code == 200
    assert client.post("/devices", json=device, headers=viewer_headers).status_code == 403
    assert client.patch("/devices/test/status", json={"status": "online"}, headers=viewer_headers).status_code == 403


def test_invalid_expired_inactive_and_deleted_users(auth_client, db_session_factory):
    client = auth_client
    now = datetime.now(timezone.utc)
    expired = jwt.encode({"sub": "admin", "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)},
                         JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    tokens = ["invalid", create_access_token("admin") + "x", expired,
              jwt.encode({"sub": "admin"}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)]
    for token in tokens:
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    token = create_access_token("viewer")
    headers = {"Authorization": f"Bearer {token}"}
    with db_session_factory.begin() as session:
        session.scalar(select(UserRow).where(UserRow.username == "viewer")).is_active = False
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert login(client, "viewer", "viewer-test-password").status_code == 401
    with db_session_factory.begin() as session:
        session.delete(session.scalar(select(UserRow).where(UserRow.username == "viewer")))
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert verify_password("password", "$argon2id$invalid") is False


def test_headers_cors_and_password_redaction(auth_client):
    client = auth_client
    response = client.post("/auth/login", json={"username": "admin", "password": ["sensitive"]})
    assert response.status_code == 422
    assert "sensitive" not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    response = client.options("/devices", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    response = client.options("/devices", headers={
        "Origin": "http://127.0.0.1:5179", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5179"
    response = client.options("/devices", headers={
        "Origin": "https://example.com", "Access-Control-Request-Method": "POST",
    })
    assert response.status_code == 400


def test_seed_users_preserves_existing(db_session_factory):
    with db_session_factory.begin() as session:
        assert seed_users(session, "admin-test-password", "viewer-test-password") == (2, 0)
    with db_session_factory.begin() as session:
        assert seed_users(session, "different-admin-password", "different-viewer-password") == (0, 2)
    with db_session_factory() as session:
        users = session.scalars(select(UserRow).order_by(UserRow.username)).all()
        assert len(users) == 2
        assert verify_password("admin-test-password", users[0].hashed_password)
        assert not verify_password("different-admin-password", users[0].hashed_password)
    with db_session_factory.begin() as session:
        with pytest.raises(ValueError):
            seed_users(session, "short", "viewer-test-password")


def test_user_constraints_and_current_role(auth_client, db_session_factory):
    headers = {"Authorization": f"Bearer {create_access_token('viewer')}"}
    with db_session_factory.begin() as session:
        session.scalar(select(UserRow).where(UserRow.username == "viewer")).role = "admin"
    assert auth_client.get("/auth/me", headers=headers).json()["role"] == "admin"
    with pytest.raises(IntegrityError), db_session_factory.begin() as session:
        session.add(UserRow(username="viewer", role="admin", hashed_password=hash_password("test-password")))
    with pytest.raises(IntegrityError), db_session_factory.begin() as session:
        session.add(UserRow(username="bad-role", role="other", hashed_password=hash_password("test-password")))
