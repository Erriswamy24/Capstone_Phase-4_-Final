# NetPulse Capstone Project

This repository contains independent NetPulse hands-on projects. See each
folder's README for its setup and usage instructions.

1. [Network monitoring](1-network-monitoring/)
2. [Python backend](2-python-backend/)
3. [Database integration](3-database-integration/)
4. [Structured logging](4-structured-logging/)
5. [Backend and frontend](5-backend-frontend/)
6. [Device management](6-backend-frontend1/)
7. [SQLite analytics](7-advanced-sqlite/)
8. [Django application](8-django/) — separate from the FastAPI and React apps
9. [Secure coding](9-secure-coding/) — includes the NetPulse dashboard

For the final FastAPI and React dashboard, follow the
[Hands-on 9 setup instructions](9-secure-coding/README.md). Local credentials
and databases are not included in this repository.

## Hands-on 1: NetPulse

NetPulse is a small, single-process FastAPI modular monolith for recording device
statuses and offline alerts. It does not ping devices or use a database. All
devices and alerts are lost when the process restarts; different server workers
also have separate state.

## Setup and start

From the `1-network-monitoring` directory, create and activate a virtual
environment, then install the requirements:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv`
interpreter in VS Code. Open http://127.0.0.1:8000/docs for the six endpoints.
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

FastAPI generates `/openapi.json` from the routes, response declarations, and
Pydantic models. Swagger UI uses that schema to display the API and examples.
Invalid device types, statuses, or IPv4 addresses return 422.

## Architecture

- **Routes** expose HTTP endpoints and translate service errors into HTTP errors.
- **Service** enforces uniqueness, missing-device checks, and status transitions.
- **Repository** owns the in-memory device and alert storage and returns copies.
- **Event** creates a timestamped alert via the repository on an online-to-offline
  transition. Registering offline or updating offline to offline does not alert.

These modules run together as one deployable application. A future database
repository could provide the same operations and be injected into the service;
the business rules can stay the same, although the repository type and database
transaction/concurrency handling would need to be adapted.
