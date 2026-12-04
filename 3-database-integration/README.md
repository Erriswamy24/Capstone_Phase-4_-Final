# NetPulse - Hands-on 3: Database Integration

NetPulse is a FastAPI modular monolith that records device statuses and offline
alerts. It does not ping devices. SQLite stores devices and alerts in
`netpulse.db` in the project working directory: **data survives server
restarts**. The database is local lab data and is ignored by Git.

## Setup and start

From this directory, create and activate a virtual environment and install the
requirements:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv`
interpreter in VS Code. Open http://127.0.0.1:8000/docs for all eight endpoints.
If another lab is using port 8000, add `--port 8001` and open
http://127.0.0.1:8001/docs. Run `python -m pytest -q` from this directory.
Tests use temporary databases, not `netpulse.db`.

## Swagger walkthrough

For exact counts, use a fresh database or different device IDs if existing data
must be retained. In `/docs`, use **Try it out** on `POST /devices`:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Register a second device using ID `SW-102`, name `Floor Switch`, type `switch`
and IP address `192.168.10.2`. `GET /devices/summary` reports two online devices
and the sorted types `router` and `switch`. PATCH `/devices/RTR-101/status`
with `{"status": "offline"}` twice; `GET /alerts` shows exactly one alert.
`GET /devices/RTR-101/probe` simulates a check and changes neither status nor
alerts. Restart the server from the same directory to verify persistence.
Duplicate IDs return 409, unknown IDs return 404, and invalid input returns 422.

Run `python -m examples.sqlite_crud_demo` to see Create, Read, Update and Delete
using a temporary database. There is no public delete endpoint. Run
`python -m examples.async_probe_demo` to compare sequential and concurrent waits.

## Architecture and runtime

- **Routes** expose HTTP endpoints; application handlers map service errors.
- **Service** enforces uniqueness, missing-device checks and status transitions.
- **Repository** implements the shared contract using SQLAlchemy and SQLite.
- **Event** stages an alert only on an online-to-offline transition. A
  request-scoped session commits the status and alert together, or rolls both
  back on failure. The original in-memory repository remains available for
  isolated service tests.

Uvicorn is an ASGI server and FastAPI is the ASGI application. ASGI supports
async endpoints such as the simulated probe, unlike the older synchronous WSGI
interface. Database routes use sync functions, and the probe's database lookup
uses a sync dependency, so synchronous database I/O runs in a worker thread
rather than blocking the async event loop.
