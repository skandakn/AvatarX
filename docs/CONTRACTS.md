# AvatarX — Service Integration Contracts

## Service Ports & Base URLs

| Service | Module | Port | Base URL (Local) |
|---|---|---|---|
| Core Backend Orchestrator | `backend-api/` | `8000` | `http://localhost:8000` |
| AI Vision Service | `ai-vision/` | `8001` | `http://localhost:8001` |
| Geo & Dumpsite Intelligence | `geo-service/` | `8002` | `http://localhost:8002` |
| Web Frontend (Staff / Driver / Admin) | `frontend-ui/` | `5173` | `http://localhost:5173` |
| Roller Conveyor Scanner | `roller-iot/` | — | Pushes to `:8001` and `:8000` |
| Vehicle Telemetry Node | `vehicle-iot/` | — | Pushes to `:8000` |

---

## Standardized 5-Bin Color & Diverter Angle Taxonomy

| Bin Color | Waste Stream | Servo Angle |
|---|---|---|
| `GREEN` | General, Paper/Cardboard & Biodegradable Waste | `10°` |
| `YELLOW` | Infectious & Blood-Contaminated Waste | `35°` |
| `RED` | Contaminated Recyclable Plastics & Tubing | `80°` |
| `WHITE` | Sharps (Needles, Syringes, Blades) | `125°` |
| `BLUE` | Medical Glassware, Vials & Ampoules | `160°` |

---

## REST & WebSocket Contracts

### 1. AI Vision Classification (`ai-vision` `:8001`)
- **`POST /api/vision/classify`** (`multipart/form-data`, field: `file`)
- Response:
```json
{
  "request_id": "req-123",
  "engine": "yolov8",
  "inference_ms": 14.2,
  "image_size": { "width": 640, "height": 480 },
  "primary_bin": "YELLOW",
  "primary_servo_angle": 35,
  "primary_disposal_instruction": "Deposit in YELLOW non-chlorinated biohazard bag...",
  "items": [
    {
      "label": "surgical_mask",
      "raw_class": "mask",
      "confidence": 0.92,
      "bbox": [40, 40, 220, 220],
      "bin_color": "YELLOW",
      "servo_angle": 35,
      "category": "Infectious & Blood-Contaminated Waste",
      "disposal_instruction": "..."
    }
  ]
}
```

### 2. Staff Waste Upload Proxy (`backend-api` `:8000`)
- **`POST /api/staff/upload-waste`** (`multipart/form-data`, field: `file`)
- Response:
```json
{
  "record_id": 1,
  "waste_class": "surgical_mask",
  "confidence": 0.92,
  "bin_color": "YELLOW",
  "servo_angle": 35,
  "disposal_guide": "Deposit in YELLOW non-chlorinated biohazard bag...",
  "detections": [...],
  "vision_source": "live"
}
```

### 3. Roller Conveyor Scanner (`backend-api` `:8000`)
- **`POST /api/scanner/events`**
```json
{
  "station_id": "ROLLER-01",
  "item_label": "surgical_mask",
  "confidence": 0.92,
  "bin_color": "YELLOW",
  "servo_angle": 35,
  "bin_fill_pct": 42.5,
  "timestamp": "2026-12-10T10:05:00+00:00"
}
```
- **`GET /api/scanner/events`** -> `{"events": [...], "bin_levels": {"YELLOW": 42.5, ...}}`
- Emits `BIN_FULL_ALERT` over `/ws/alerts` if `bin_fill_pct > 85.0`.

### 4. Trips & Pre-Load Registration (`backend-api` `:8000`)
- **`POST /api/trips/start`**
```json
{
  "trip_id": "TRIP-101",
  "truck_id": "VAN-01",
  "pre_load_kg": 150.0,
  "dumpsite_id": "SITE-01",
  "timestamp": "2026-12-10T10:00:00+00:00"
}
```
- **`GET /api/trips/active`** -> `{"trips": [...]}`

### 5. Vehicle Telemetry & Smart Alerts (`backend-api` `:8000`)
- **`POST /api/telemetry`**
```json
{
  "truck_id": "VAN-01",
  "trip_id": "TRIP-101",
  "lat": 12.9716,
  "lng": 77.5946,
  "speed_kmh": 28.4,
  "heading": 45.0,
  "pre_load_kg": 150.0,
  "current_load_kg": 149.8,
  "tailgate_open": false,
  "exit_fall_detected": false,
  "timestamp": "2026-12-10T10:05:00+00:00"
}
```
- Alert Rules:
  - `exit_fall_detected == true` -> `WASTE_FALL_DETECTED` (`CRITICAL`)
  - `abs(current_load_kg - pre_load_kg) / pre_load_kg > 0.03` outside authorized dumpsite -> `WEIGHT_VARIANCE_ALERT` (`HIGH`)
  - Unauthorized stop from Geo Service (`POST /api/geo/check-location`) -> `UNAUTHORIZED_STOP_ALERT` (`HIGH`)

### 6. Geo Service & Dumpsite Proxy (`backend-api` `:8000` <-> `geo-service` `:8002`)
- **`GET /api/geo/sites`** -> `{"sites": [...], "alerts": [...], "geo_source": "live|fallback", "cached": false}`
- **`POST http://localhost:8002/api/geo/check-location`** -> `{"lat": 12.97, "lng": 77.59, "dumpsite_id": "SITE-01", "speed_kmh": 0.0}`

### 7. Alerts Feed & WebSocket (`backend-api` `:8000`)
- **`GET /api/alerts`** (`?acknowledged=false&limit=50`) -> `{"alerts": [...], "count": N}`
- **`POST /api/alerts/{id}/acknowledge`** -> `{"status": "acknowledged", "alert": {...}}`
- **`WS /ws/alerts`** broadcasts:
```json
{
  "id": 12,
  "type": "WASTE_FALL_DETECTED",
  "event_type": "WASTE_FALL_DETECTED",
  "severity": "CRITICAL",
  "source": "vehicle-iot",
  "truck_id": "VAN-01",
  "trip_id": "TRIP-101",
  "message": "Waste fall / open tailgate detected on VAN-01 at (12.9788, 77.6031)",
  "live_weight_kg": 149.8,
  "timestamp": "2026-12-10T10:05:01+00:00"
}
```
