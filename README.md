# FOG MODE
## Smart Train Connection Monitoring & Passenger Alert System

FOG MODE helps a passenger assess the risk of missing a connecting train. A passenger saves a two-leg journey; the system estimates the first train's arrival, calculates the remaining connection slack, assigns a risk state, and records alert events. A local monitoring cycle can re-check saved journeys and produce simulated passenger notifications.

> **Prototype / simulation notice:** This repository currently uses simulated train-delay scenarios and a fictional alternative-train dataset. It is not connected to live Indian Railways data. Local notifications are stored in a local outbox; no SMS, email, or push message is delivered. The current local implementation does not integrate AWS services.

## Features

- Create, list, update, and delete saved journeys.
- Analyse a saved journey using timezone-aware scheduled arrival and connecting departure timestamps.
- Estimate arrival time and account for feed age / uncertainty.
- Classify a connection as `SAFE`, `AT_RISK`, or `CRITICAL`.
- Generate persistent alert-state transitions and alert history.
- Run a one-time monitoring cycle for saved journeys.
- Run a periodic local monitoring worker.
- Store simulated notification records in a JSON Lines outbox.
- Evaluate fictional alternative-train timetable entries on a shared simulated timeline.
- View and operate the system through a Next.js dashboard.

## Architecture

```mermaid
flowchart TD
    U[Passenger / Demo User] --> UI[Next.js Dashboard]
    UI --> API[FastAPI REST API]
    API --> JI[Journey Intelligence]
    JI --> AE[Arrival Estimator]
    JI --> RE[Connection Risk Engine]
    API --> DB[(SQLite Journey & Alert Store)]
    API --> MON[Monitoring Service]
    WORKER[Local Monitoring Worker] --> MON
    MON --> JI
    MON --> ALERT[Persistent Alert Service]
    ALERT --> DB
    MON --> ALT[Alternative Train Engine]
    MON --> OUTBOX[Local Notification Outbox]
    OUTBOX --> FILE[(JSONL file)]
```

### Local technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend API | Python, FastAPI, Pydantic |
| Persistence | SQLite |
| Journey / risk logic | Python modules in `engine/` |
| Monitoring | Python local worker |
| Notifications | Local JSONL outbox (simulated only) |
| Tests | Pytest |

## Project structure

```text
FOG-MODE/
├── backend/
│   ├── app.py
│   ├── database.py
│   ├── schemas.py
│   ├── alert_service.py
│   ├── monitoring_service.py
│   ├── monitor_worker.py
│   └── local_notification_service.py
├── data/
│   ├── alternative_trains.json
│   └── train_simulator.py
├── engine/
│   ├── arrival_estimator.py
│   ├── risk_engine.py
│   ├── journey_intelligence.py
│   ├── alternative_engine.py
│   └── alert_engine.py
├── frontend/
│   └── src/app/
├── tests/
└── requirements.txt
```

## Run locally

### Requirements

- Python 3.11 or newer (the project was developed and tested in a Python 3.14 environment).
- Node.js 20 or newer and npm.
- Git (optional).

### 1. Backend

From the repository root:

```bash
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

**Windows Git Bash**
```bash
source .venv/Scripts/activate
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

Install dependencies and start the API:

```bash
python -m pip install -r requirements.txt
python -m uvicorn backend.app:app --reload
```

- API root: http://127.0.0.1:8000
- Interactive API docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

### 2. Frontend

Open a second terminal:

```bash
cd frontend
npm install
```

Create `frontend/.env.local` with:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

Start the dashboard:

```bash
npm run dev
```

Open http://localhost:3000.

### 3. Periodic local monitoring (optional)

With the backend running, open another terminal at the repository root, activate `.venv`, and run:

```bash
python -m backend.monitor_worker --scenario unstable_feed --interval 300
```

This runs a local Python worker. It is **not** AWS EventBridge or Lambda.

## Main API routes

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/` | API status |
| `GET` | `/health` | API and SQLite health |
| `POST` | `/journeys` | Save a passenger journey |
| `GET` | `/journeys` | List saved journeys |
| `GET` | `/journeys/{journey_id}` | Retrieve one journey |
| `PATCH` | `/journeys/{journey_id}` | Update a journey |
| `DELETE` | `/journeys/{journey_id}` | Delete a journey |
| `POST` | `/journeys/{journey_id}/analyze` | Analyse journey and connection risk |
| `GET` | `/journeys/{journey_id}/alert-state` | Get persistent alert state |
| `GET` | `/journeys/{journey_id}/alerts` | Get journey alert history |
| `POST` | `/monitor/run` | Run one monitoring cycle |
| `GET` | `/monitor/notifications` | Read simulated local notifications |
| `POST` | `/analyze-journey` | Run the original manual risk-analysis endpoint |

The journey create schema requires timezone-aware ISO 8601 timestamps. Example format: `2026-12-20T14:30:00+05:30`.

Supported simulation scenarios: `normal`, `moderate_delay`, `heavy_delay`, and `unstable_feed`.

## Tests and quality checks

From the repository root:

```bash
python -m pytest -q
```

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

The project archive reviewed for this submission preparation contains **42 passing backend tests**. Re-run the commands above after any code changes and on the machine used for the final demo.

## Demo flow

1. Start the backend and frontend.
2. Open the dashboard and create a two-leg journey with future, timezone-aware timestamps.
3. Select the journey and run journey analysis.
4. Show the calculated connection slack, risk state, and recommendation.
5. Run a monitoring cycle using `heavy_delay` or `unstable_feed`.
6. Show the monitoring summary, persistent alert history, and local notification feed.
7. Explain that alternative train results and train status are simulated examples.

Use a clean test journey with dates appropriate to the demo time. Avoid using old saved database records from previous development sessions.

## Limitations and responsible use

- No live railway status, delay, platform, cancellation, or timetable feed is connected.
- Alternative trains are fictional sample records; they are not verified, route-matched, bookable, or official services.
- The local notification outbox records demo messages only. It does not deliver SMS, email, or push notifications.
- The local worker is not a cloud scheduler.
- SQLite and local Python services are not AWS DynamoDB, Lambda, EventBridge, or SNS.
- Do not use this prototype as the sole basis for real travel decisions. Confirm train information with official railway sources.

## Hackathon submission note

Describe the current build accurately as a **local simulation/prototype**. If the event requires deployed AWS services or specific AWS integrations, this archive does not demonstrate those integrations. Confirm with the organizers whether a local implementation is eligible before claiming AWS-service compliance.

## License

Add a license file if you intend to distribute this project as open source. No license is currently specified in this repository.
