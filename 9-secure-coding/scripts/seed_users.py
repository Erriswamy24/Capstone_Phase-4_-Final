import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import database, models
from app.security import hash_password


def seed_users(session: Session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    if len(admin_password) < 12 or len(viewer_password) < 12:
        raise ValueError("Both demo passwords must be at least 12 characters.")
    inserted = 0
    for username, role, password in (
        ("admin", "admin", admin_password),
        ("viewer", "viewer", viewer_password),
    ):
        existing = session.scalar(select(models.UserRow).where(models.UserRow.username == username))
        if existing is None:
            session.add(models.UserRow(username=username, role=role, hashed_password=hash_password(password)))
            inserted += 1
    return inserted, 2 - inserted


def main() -> None:
    admin_password = os.environ.get("DEMO_ADMIN_PASSWORD", "")
    viewer_password = os.environ.get("DEMO_VIEWER_PASSWORD", "")
    if len(admin_password) < 12 or len(viewer_password) < 12:
        raise SystemExit("Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD locally, each at least 12 characters.")
    models.Base.metadata.create_all(bind=database.engine)
    with database.SessionLocal.begin() as session:
        inserted, skipped = seed_users(session, admin_password, viewer_password)
    print(f"Inserted: {inserted}; skipped: {skipped}")


if __name__ == "__main__":
    main()
