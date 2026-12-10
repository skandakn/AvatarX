# AvatarX — `frontend-ui`

React + Vite + Tailwind CSS + Leaflet (`react-leaflet`) web application for Bio-Medical Waste Segregation, Driver Transit Alert HUD, and Population-Safe Fleet & Dumpsite Planning.

## Quick Start

```bash
cd frontend-ui
cp .env.example .env
npm install
npm run dev
```

The app runs on **http://localhost:5173** and connects to the FastAPI/WebSocket backend configured via `VITE_API_URL` (default `http://localhost:8000`).

## Features

1. **Demo Mode / Mock Data Fallback Toggle**
   - Built-in header toggle lets you run 100% independently with realistic mock CV detections, conveyor events, WebSocket alert simulations, and geospatial dumpsites even when the backend is offline.
2. **Tab 1 — Staff Segregation & Roller Scanner**
   - Drag-and-drop / file / camera upload (`POST /api/staff/upload-waste`) with normalized bounding boxes, waste class, confidence score, color-coded bin badge (`Yellow`, `Red`, `White`, `Blue`, `Green`), and step-by-step disposal guide.
   - Live **Baggage Roller Scanner** conveyor sorting log (`GET /api/scanner/events`) and visual bin fill-level progress bars.
3. **Tab 2 — Driver Alert HUD (Mobile-Friendly)**
   - Displays assigned authorized dumping site (lowest population-density impact) and pre-load vs. live truck-bed weight.
   - Connects to `WS /ws/alerts` and triggers a **Web Audio API siren** + **flashing full-screen banner** on `WASTE_FALL_DETECTED`, `WEIGHT_VARIANCE_ALERT`, and `ILLEGAL_DUMP_ALERT`.
4. **Tab 3 — Admin Fleet Map & Population-Safe Dumpsite Planner**
   - Interactive **Leaflet** map with live truck GPS marker, route breadcrumb, and population-density risk heatmap / suitability markers from `GET /api/geo/sites` (click to inspect `pop_density_per_km2` and residential buffer distance).
   - Pre-load vs. transit weight chart and live compliance alert table.
