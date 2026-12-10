# AvatarX — Core Backend Orchestrator (`backend-api`)

FastAPI + SQLite orchestrator on port `8000` connecting `ai-vision` (`:8001`), `geo-service` (`:8002`), `roller-iot`, `vehicle-iot`, and `frontend-ui` (`:5173`) with real-time WebSocket alerts (`/ws/alerts`).

## Quickstart

```bash
cd backend-api
pip install -r requirements.txt
python seed_demo.py
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive OpenAPI docs: `http://localhost:8000/docs`

## Endpoints

| Method & Path | Purpose |
|---|---|
| `GET /health` | Service health & active WebSocket count |
| `WS /ws/alerts` | Real-time alert stream for Driver HUD & Admin |
| `POST /api/staff/upload-waste` | Proxies image to Vision (`:8001`), logs segregation record |
| `POST /api/scanner/events` | Ingests `roller-iot` scan & emits `BIN_FULL_ALERT` if `> 85%` |
| `GET /api/scanner/events` | Returns recent scanner events & per-bin fill levels |
| `POST /api/trips/start` | Registers `trip_id`, `truck_id`, `pre_load_kg`, `dumpsite_id` |
| `GET /api/trips/active` | Lists active waste transport trips |
| `POST /api/telemetry` | Evaluates GPS via Geo (`:8002`), fall & 3% weight variance alerts |
| `GET /api/geo/sites` | Proxies & caches population-density dumpsite recommendations |
| `GET /api/alerts` | Lists compliance, safety, and bin-capacity alerts |
| `POST /api/alerts/{id}/acknowledge` | Marks an alert acknowledged |

## Tests

```bash
python -m pytest tests/ -v
```
