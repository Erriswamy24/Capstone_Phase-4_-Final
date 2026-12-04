import subprocess
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import select

from app.db.models import DeviceRow
from scripts.seed_devices import DEMO_DEVICES, seed_devices


def test_seed_preserves_existing_records_and_is_repeatable(db_session_factory):
    with db_session_factory.begin() as session:
        session.add(DeviceRow(
            device_id="EXISTING",
            name=DEMO_DEVICES[0][0],
            device_type="server",
            ip_address="10.0.0.1",
            status="offline",
        ))
    with db_session_factory.begin() as session:
        assert seed_devices(session) == (14, 1)
    with db_session_factory.begin() as session:
        assert seed_devices(session) == (0, 15)
    with db_session_factory() as session:
        rows = session.scalars(select(DeviceRow)).all()
        assert len(rows) == 15
        existing = session.get(DeviceRow, "EXISTING")
        assert (existing.name, existing.ip_address, existing.status) == (
            DEMO_DEVICES[0][0], "10.0.0.1", "offline"
        )
        expected = {(name, kind, ip, status) for name, kind, ip, status in DEMO_DEVICES[1:]}
        actual = {(row.name, row.device_type, row.ip_address, row.status)
                  for row in rows if row.device_id != "EXISTING"}
        assert actual == expected


def test_documented_script_runs_twice_in_isolated_directory(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "seed_devices.py"
    for expected in ("Inserted: 15; skipped: 0", "Inserted: 0; skipped: 15"):
        result = subprocess.run(
            [sys.executable, str(script)], cwd=tmp_path, text=True,
            capture_output=True, check=True,
        )
        assert expected in result.stdout
    with sqlite3.connect(tmp_path / "netpulse.db") as db:
        rows = dict(db.execute("SELECT name, device_id FROM devices"))
    assert len(rows) == 15
    assert rows["Cisco-Core-Router-01"] == "RTR-D01"
    assert rows["Cisco-Edge-Switch-01"] == "SW-D01"
    assert rows["App-Server-01"] == "SRV-D01"
    assert all(len(value) <= 7 for value in rows.values())
