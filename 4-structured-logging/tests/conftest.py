import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import database, models


@pytest.fixture
def db_session_factory(tmp_path, monkeypatch):
    from app.main import app

    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    models.Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", factory)

    def override_get_session():
        yield from database.get_session()

    app.dependency_overrides[database.get_session] = override_get_session
    try:
        yield factory
    finally:
        app.dependency_overrides.pop(database.get_session, None)
        engine.dispose()


@pytest.fixture
def admin_headers(db_session_factory):
    from app.db.models import UserRow
    from app.security import create_access_token, hash_password

    with db_session_factory.begin() as session:
        session.add(UserRow(username="test-admin", hashed_password=hash_password("test-password"), role="admin"))
    return {"Authorization": f"Bearer {create_access_token('test-admin')}"}
