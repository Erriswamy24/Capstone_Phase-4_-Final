import argparse
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import database, models


MARKERS = tuple(
    f"DEMO netpulse-analytics-7b6df5c6 alert {number}" for number in range(1, 5)
)


def seed_alerts(session: Session) -> tuple[int, int]:
    devices = session.scalars(select(models.DeviceRow).order_by(models.DeviceRow.device_id)).all()
    if len(devices) < 2:
        raise ValueError("At least two existing devices are required to seed demo alerts.")
    existing = set(session.scalars(select(models.AlertRow.message).where(
        models.AlertRow.message.in_(MARKERS)
    )))
    inserted = 0
    for index, marker in enumerate(MARKERS):
        if marker not in existing:
            session.add(models.AlertRow(
                device_id=devices[0 if index < 2 else 1].device_id,
                message=marker,
                timestamp=datetime.now(timezone.utc),
            ))
            inserted += 1
    return inserted, len(MARKERS) - inserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or remove only marked NetPulse demo alerts.")
    parser.add_argument("--cleanup", action="store_true", help="Remove marked demo alerts")
    args = parser.parse_args()
    db_path = Path("netpulse.db").resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"Database not found: {db_path}. Run from the project directory.")
    backup_path = db_path.with_name(f"netpulse.db.backup-{uuid4().hex}")
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as source:
        with sqlite3.connect(backup_path) as backup:
            source.backup(backup)
    print(f"Database backup: {backup_path}")
    with database.SessionLocal.begin() as session:
        if args.cleanup:
            result = session.execute(delete(models.AlertRow).where(models.AlertRow.message.in_(MARKERS)))
            print(f"Removed {result.rowcount} marked demo alerts.")
        else:
            inserted, skipped = seed_alerts(session)
            session.flush()
            ids = session.scalars(select(models.AlertRow.id).where(models.AlertRow.message.in_(MARKERS)).order_by(models.AlertRow.id)).all()
            print(f"Inserted: {inserted}; skipped: {skipped}; demo alert IDs: {ids}")


if __name__ == "__main__":
    main()
