# AvatarX — Geo-Dumpsite & Anti-Illegal-Dumping Service (`geo-dumpsite/`)

FastAPI geospatial microservice (`geopandas`, `shapely`, optional `osmnx`) running on port `8002` to:
1. Score and rank the **Top 5 population-safe dumping/treatment sites** based on population density, residential proximity, `>= 1 km` water-body exclusion buffers, and road accessibility.
2. Detect **unauthorized stops or illegal dumping** from live truck GPS + tailgate + weight-drop telemetry.

Adapted from open-source GIS patterns in:
- [`saswat97/GIS_Small_Python_Projects`](https://github.com/saswat97/GIS_Small_Python_Projects) (`geopandas` + gridded population density analysis)
- [`gboeing/osmnx-examples`](https://github.com/gboeing/osmnx-examples) (`osmnx` road, residential, and waterbody spatial extraction)

---

## Quick Start

```bash
cd geo-dumpsite

# 1. Create virtual environment & install dependencies
uv venv --python 3.11
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

uv pip install -r requirements.txt

# 2. Start API server on port 8002
uvicorn main:app --host 0.0.0.0 --port 8002 --reload
```

---

## Endpoints & Curl Tests

### 1. Health Check
```bash
curl -s http://localhost:8002/health
```

### 2. Recommend Top 5 Dumping Sites (`POST /api/geo/recommend-sites`)
Runs in `< 1s` using the built-in spatial grid (or set `"use_osm": true` to query live OpenStreetMap features via OSMnx):
```bash
curl -s -X POST "http://localhost:8002/api/geo/recommend-sites" \
  -H "Content-Type: application/json" \
  -d '{"lat": 12.9716, "lng": 77.5946, "radius_km": 15, "use_osm": false}'
```

### 3. Check Truck Location / Illegal Dumping (`POST /api/geo/check-location`)
```bash
curl -s -X POST "http://localhost:8002/api/geo/check-location" \
  -H "Content-Type: application/json" \
  -d '{"truck_id": "VAN-01", "lat": 12.9716, "lng": 77.5946, "speed_kmh": 0.0, "stop_duration_sec": 95, "tailgate_open": false}'
```

---

## Run Tests & Docker

```bash
pytest -v
```

```bash
docker build -t avatarx-geo-dumpsite .
docker run -p 8002:8002 avatarx-geo-dumpsite
```
