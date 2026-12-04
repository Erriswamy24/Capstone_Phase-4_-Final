# NetPulse - Hands-on 9: Secure Coding

This is a separate Hands-on 9 snapshot. Its database and ignored local demo
credentials were copied from the existing project; later changes in the two
folders are independent. Treat the local `.env`, database and backups as
private. The original project remains unchanged.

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
python -m uvicorn app.main:app --reload --no-access-log --port 8009
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv`
interpreter in VS Code. Open http://127.0.0.1:8009/docs for the endpoints.
Run `python -m pytest -q`
from this directory.
Tests use temporary databases, not `netpulse.db`.
Disable Uvicorn access logs as above so query strings are not printed by the
server's separate, plain-text access logger.

When this lab is kept in a separate folder, its database is a snapshot of the
Hands-on 3 data; subsequent changes in the two folders are independent.

## Authentication setup

The API now requires a bearer token for device, alert and analytics routes.
Health, login and local API documentation remain public. The signing key is
read from `JWT_SECRET_KEY` or generated once in the ignored `.jwt_secret` file.
Never commit or share the key, passwords, tokens, `.env`, or database backups.

Copy `.env.example` to `.env` and set `DEMO_ADMIN_PASSWORD` and
`DEMO_VIEWER_PASSWORD` locally to passwords of at least 12 characters.
Do not paste them into chat. Then run `python -m scripts.seed_users` twice:
the second run skips existing users without changing passwords or roles.
The usernames are `admin` and `viewer`. The server creates the users table
alongside the existing tables at startup. Existing devices and alerts remain.

Sign in on the React dashboard. For Swagger, call `POST /auth/login`, use its
access token in the **Authorize** dialog, and avoid screenshots showing tokens.
Viewers can read data; only admins can create devices or change statuses.
Tokens live in browser memory only, so refresh or logout requires signing in
again. HTTP is for local development only. No MFA, refresh tokens, token
revocation, password reset or production rate limiting is provided.

## Swagger walkthrough

After authentication, use different device IDs if existing data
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

## Device search and demo data

`GET /devices` returns a JSON list sorted by device ID. Optional `status` and
`device_type` parameters filter exact values; `search` matches device ID, name
or IP address case-insensitively. Combine filters as needed. `limit` must be
between 1 and 100 and `offset` must be nonnegative. Without either parameter
all matches are returned; an offset without a limit uses a page size of 50.

From the project directory, run `python scripts/seed_devices.py` to add the 15
Hands-on 5 demo devices. Run it again to see the inserted and skipped counts.
The script skips entries when their name or IP is already present, and never
overwrites existing devices. It assigns deterministic short IDs such as
`RTR-D01` because this application's API requires an ID. The script uses the same working
directory database as the server; it does not affect the Hands-on 3 database.

For the React dashboard, start this backend on port 8009, then in another
terminal run `cd frontend`, `npm install`, `npm run build`, and `npm run dev`.
Open http://127.0.0.1:5179/. The development proxy forwards requests to the
backend. The
dashboard loads its inventory from SQLite via the API.
Use Add Device to register a device (the device ID is required). Search, status
and type filters can be combined; summary cards always show the full inventory.

`GET /analytics/devices` supplies grouped device counts, alert counts (including
devices without alerts), repeat-alert devices, and the latest alert per device.
The dashboard displays these analytics from the API.

To demonstrate alert analytics, run `python scripts/seed_demo_alerts.py` twice.
Each run backs up `netpulse.db` before writing and reports the backup path and
demo alert IDs. At least two devices must already exist. The second run skips
existing marked alerts. To remove only these demo alerts, run
`python scripts/seed_demo_alerts.py --cleanup`; it also makes a backup first.
Backups contain local data and are excluded from Git.

## Structured logging and tracing

Application events are JSON with `event`, `level`, `timestamp`, and, for HTTP
requests, `request_id`. A request ID identifies one HTTP request; `device_id`
identifies the device across many requests. Supply a 1-64 character
`X-Request-ID` containing only letters, digits, underscores or hyphens; an
invalid or absent ID is replaced with a generated ID. The response returns the
accepted or generated ID. For example, with a registered online `RTR-401`:

```bash
curl -i -X PATCH 'http://127.0.0.1:8009/devices/RTR-401/status' \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"offline"}'
```

Search the console for `lab-trace-401` to correlate `device_status_changed`,
`offline_alert_created`, and `request_completed`. Completion records include
the HTTP method, route template, status and duration, without query strings.
INFO describes normal work, WARNING denotes handled domain errors, and ERROR
records unexpected failures with sanitized stack frames. Business events are
emitted as work is staged; check the completion status to determine whether the
request committed successfully.

Never log request bodies, credentials, personal data or raw exception messages.
Top-level fields named `password`, `token`, `api_key`, `authorization` or
`secret` are masked case-insensitively as a last resort; nested values and
arbitrary text are not protected. Keep secrets out of exception messages too:
Uvicorn may separately print unhandled exception tracebacks.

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
