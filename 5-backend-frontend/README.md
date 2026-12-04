# NetPulse - Hands-on 5: FastAPI and React

This is a separate Hands-on 5 snapshot. Its SQLite database was copied from
the existing project; subsequent changes in the two folders are independent.
Keep this unauthenticated development application on localhost only. Login,
registration controls and analytics belong to later labs.

## Backend

From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/seed_devices.py
python -m uvicorn app.main:app --reload --no-access-log --port 8005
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

Open http://127.0.0.1:5175/. The proxy sends `/devices` to port 8005, so that
port must run this snapshot, not another lab. The dashboard shows live
inventory and online/offline totals from SQLite. See `/docs` for the API.
