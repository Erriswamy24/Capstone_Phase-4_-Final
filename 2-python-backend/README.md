# NetPulse

NetPulse is a small, single-process FastAPI modular monolith for recording device
statuses and offline alerts. It does not ping devices or use a database. All
devices and alerts are lost when the process restarts; different server workers
also have separate state.

## Setup and start

From this directory, create and activate a virtual environment, then install the
requirements:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv`
interpreter in VS Code. Open http://127.0.0.1:8000/docs for all eight endpoints.
Run `python -m pytest -q` from this directory.

## Swagger walkthrough

For a clean walkthrough, restart the server after code edits. In `/docs`, use
**Try it out** on `POST /devices` and submit:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. For `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit
`{"status": "offline"}`. Expect 200 and an offline device. Execute the same
PATCH again; `GET /alerts` should still show exactly one alert. Registering the
same ID again returns 409. If the ID already exists, restart or use `RTR-102`.

Register a second device with a different ID and type, then use
`GET /devices/summary` to see status counts and sorted unique types. The
`GET /devices/{device_id}/probe` endpoint simulates a network wait; it does not
contact a device or change its status or alerts. Run
`python -m examples.async_probe_demo` to compare sequential and concurrent waits.

FastAPI generates `/openapi.json` from the routes, response declarations, and
Pydantic models. Swagger UI uses that schema to display the API and examples.
Invalid device types, statuses, or IPv4 addresses return 422.

## Architecture

- **Routes** expose HTTP endpoints; application exception handlers translate
  service errors into HTTP errors.
- **Service** enforces uniqueness, missing-device checks, and status transitions.
- **Repository** owns the in-memory device and alert storage and returns copies.
- **Event** creates a timestamped alert via the repository on an online-to-offline
  transition. Registering offline or updating offline to offline does not alert.

These modules run together as one deployable application. A future database
repository could provide the same operations and be injected into the service;
the business rules can stay the same by implementing the repository protocol,
although database transaction and concurrency handling would need attention.
