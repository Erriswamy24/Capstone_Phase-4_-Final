# NetPulse - Hands-on 7: SQLite Analytics

This is a separate Hands-on 7 snapshot. Its SQLite database was copied from
Hands-on 6; subsequent changes in the folders are independent. Keep this
unauthenticated development application on localhost only. Login belongs to
Hands-on 9.

## Backend

From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/seed_devices.py
python -m uvicorn app.main:app --reload --no-access-log --port 8007
```

`GET /devices` returns a list sorted by ID and supports optional `status`,
`device_type`, `search`, `limit` (1–100) and `offset` (0 or greater).
With no limit or offset, all matches are returned. Offset without limit uses a
page size of 50. The seed skips existing names or IP addresses and never
overwrites them; repeat it to confirm it adds no duplicates. Demo IDs are
short and deterministic, such as `RTR-D01` and `SW-D01`.

## Dashboard

In another terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open http://127.0.0.1:5177/. The proxy sends `/devices` to port 8007, so that
port must run this snapshot, not another lab. The dashboard shows live
inventory and online/offline totals from SQLite. See `/docs` for the API.
Use **Add Device** to register a device. Search, status and type filters use
the backend and can be combined; **Clear Filters** restores the full table.
The summary cards always reflect all devices.

`GET /analytics/devices` supplies grouped device counts, alert counts (including
devices without alerts), repeat-alert devices, and the latest alert per device.
The dashboard displays these analytics from the API.

Run `python scripts/seed_demo_alerts.py` twice to demonstrate repeatable alerts.
It backs up the database before writing; `python scripts/seed_demo_alerts.py
--cleanup` backs it up and removes only marked demo alerts. The snapshot may
already contain these demo alerts, in which case both runs skip them.
