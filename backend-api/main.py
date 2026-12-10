"""AvatarX Core Backend Orchestrator (FastAPI + SQLite + WebSocket Alerts)."""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Dict, List, Optional

import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from clients import ServiceClients
from config import Settings
from database import get_db, init_db
from models import (
    AlertRecord,
    BinStatus,
    ScannerEventRecord,
    SegregationRecord,
    TelemetryRecord,
    TripRecord,
)
from schemas import (
    AcknowledgeResponse,
    AlertResponse,
    ScannerEventCreate,
    TelemetryIngestRequest,
    TripStartRequest,
)
from ws_manager import AlertConnectionManager

LOGGER = logging.getLogger("backend_api")

settings = Settings.from_env()
clients = ServiceClients(settings)
ws_manager = AlertConnectionManager()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Central orchestrator for AvatarX waste segregation, roller scanner, vehicle telemetry, and compliance alerts.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_alert(record: AlertRecord) -> AlertResponse:
    try:
        metadata = json.loads(record.metadata_json or "{}")
    except json.JSONDecodeError:
        metadata = {}
    return AlertResponse(
        id=record.id,
        alert_type=record.alert_type,
        severity=record.severity,
        source=record.source,
        truck_id=record.truck_id,
        station_id=record.station_id,
        trip_id=record.trip_id,
        message=record.message,
        metadata=metadata,
        acknowledged=record.acknowledged,
        acknowledged_at=record.acknowledged_at.isoformat() if record.acknowledged_at else None,
        created_at=record.created_at.isoformat() if record.created_at else _utc_iso(),
    )


async def _create_and_broadcast_alert(
    db: Session,
    *,
    alert_type: str,
    severity: str,
    source: str,
    message: str,
    truck_id: Optional[str] = None,
    station_id: Optional[str] = None,
    trip_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    live_weight_kg: Optional[float] = None,
) -> AlertRecord:
    record = AlertRecord(
        alert_type=alert_type,
        severity=severity,
        source=source,
        truck_id=truck_id,
        station_id=station_id,
        trip_id=trip_id,
        message=message,
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    ws_payload: Dict[str, Any] = {
        "id": record.id,
        "type": alert_type,
        "event_type": alert_type,
        "severity": severity,
        "source": source,
        "truck_id": truck_id,
        "station_id": station_id,
        "trip_id": trip_id,
        "message": message,
        "metadata": metadata or {},
        "timestamp": record.created_at.isoformat() if record.created_at else _utc_iso(),
    }
    if live_weight_kg is not None:
        ws_payload["live_weight_kg"] = live_weight_kg

    await ws_manager.broadcast(ws_payload)
    return record


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "backend-api",
        "port": settings.port,
        "ws_clients": ws_manager.active_count,
        "vision_service_url": settings.vision_service_url,
        "geo_service_url": settings.geo_service_url,
    }


@app.websocket("/ws/alerts")
async def alerts_websocket(websocket: WebSocket) -> None:
    """Real-time alert stream for Driver HUD and Admin Dashboard."""
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@app.post("/api/staff/upload-waste")
async def staff_upload_waste(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Proxy waste photo to Member 1's Vision API and persist segregation record."""
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    filename = file.filename or "upload.jpg"
    result = await clients.classify_waste_image(
        image_bytes=image_bytes,
        filename=filename,
        content_type=file.content_type or "image/jpeg",
    )

    record = SegregationRecord(
        filename=filename,
        waste_class=result["waste_class"],
        confidence=result["confidence"],
        bin_color=result["bin_color"],
        servo_angle=result["servo_angle"],
        disposal_guide=result["disposal_guide"],
        vision_source=result["vision_source"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "record_id": record.id,
        **result,
    }


@app.post("/api/scanner/events", status_code=201)
async def ingest_scanner_event(
    payload: ScannerEventCreate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest conveyor/roller scanner event and emit BIN_FULL_ALERT if fill > threshold."""
    bin_color = payload.bin_color.strip().upper()
    event = ScannerEventRecord(
        station_id=payload.station_id,
        item_label=payload.item_label,
        confidence=payload.confidence,
        bin_color=bin_color,
        servo_angle=payload.servo_angle,
        bin_fill_pct=payload.bin_fill_pct,
        timestamp=payload.timestamp,
    )
    db.add(event)

    bin_row = db.execute(
        select(BinStatus).where(
            BinStatus.station_id == payload.station_id,
            BinStatus.bin_color == bin_color,
        )
    ).scalar_one_or_none()
    if bin_row is None:
        bin_row = BinStatus(
            station_id=payload.station_id,
            bin_color=bin_color,
            fill_pct=payload.bin_fill_pct,
        )
        db.add(bin_row)
    else:
        bin_row.fill_pct = payload.bin_fill_pct

    db.commit()
    db.refresh(event)

    alert_triggered: Optional[AlertResponse] = None
    if payload.bin_fill_pct > settings.bin_alert_threshold_pct:
        alert_record = await _create_and_broadcast_alert(
            db,
            alert_type="BIN_FULL_ALERT",
            severity="WARNING" if payload.bin_fill_pct < 95.0 else "CRITICAL",
            source="roller-iot",
            station_id=payload.station_id,
            message=f"{payload.station_id} {bin_color} bin at {payload.bin_fill_pct:.1f}% capacity",
            metadata={
                "bin_color": bin_color,
                "bin_fill_pct": payload.bin_fill_pct,
                "threshold_pct": settings.bin_alert_threshold_pct,
            },
        )
        alert_triggered = _serialize_alert(alert_record)

    return {
        "status": "accepted",
        "event_id": event.id,
        "station_id": event.station_id,
        "bin_color": bin_color,
        "bin_fill_pct": payload.bin_fill_pct,
        "alert": alert_triggered.model_dump() if alert_triggered else None,
    }


@app.get("/api/scanner/events")
def list_scanner_events(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return recent scanner segregation events and latest per-bin fill levels."""
    rows = db.execute(
        select(ScannerEventRecord).order_by(desc(ScannerEventRecord.id)).limit(limit)
    ).scalars().all()
    bin_rows = db.execute(select(BinStatus)).scalars().all()

    bin_levels: Dict[str, float] = {
        "YELLOW": 0.0,
        "RED": 0.0,
        "WHITE": 0.0,
        "BLUE": 0.0,
        "GREEN": 0.0,
    }
    for row in bin_rows:
        bin_levels[row.bin_color] = round(row.fill_pct, 1)

    return {
        "events": [
            {
                "id": r.id,
                "station_id": r.station_id,
                "item_label": r.item_label,
                "confidence": r.confidence,
                "bin_color": r.bin_color,
                "servo_angle": r.servo_angle,
                "bin_fill_pct": r.bin_fill_pct,
                "timestamp": r.timestamp,
            }
            for r in rows
        ],
        "bin_levels": bin_levels,
    }


@app.post("/api/trips/start", status_code=201)
def start_trip(
    payload: TripStartRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Register a truck trip with dock pre-load weight and target dumpsite."""
    existing_active = db.execute(
        select(TripRecord).where(
            TripRecord.truck_id == payload.truck_id,
            TripRecord.status == "ACTIVE",
            TripRecord.trip_id != payload.trip_id,
        )
    ).scalars().all()
    for prev in existing_active:
        prev.status = "COMPLETED"

    trip = db.execute(
        select(TripRecord).where(TripRecord.trip_id == payload.trip_id)
    ).scalar_one_or_none()
    started_at = payload.timestamp or _utc_iso()

    if trip is None:
        trip = TripRecord(
            trip_id=payload.trip_id,
            truck_id=payload.truck_id,
            pre_load_kg=payload.pre_load_kg,
            dumpsite_id=payload.dumpsite_id,
            status="ACTIVE",
            started_at=started_at,
        )
        db.add(trip)
    else:
        trip.truck_id = payload.truck_id
        trip.pre_load_kg = payload.pre_load_kg
        trip.dumpsite_id = payload.dumpsite_id
        trip.status = "ACTIVE"
        trip.started_at = started_at

    db.commit()
    db.refresh(trip)

    return {
        "status": "started",
        "trip_id": trip.trip_id,
        "truck_id": trip.truck_id,
        "pre_load_kg": trip.pre_load_kg,
        "dumpsite_id": trip.dumpsite_id,
        "started_at": trip.started_at,
    }


@app.get("/api/trips/active")
def list_active_trips(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """List all currently active waste transport trips."""
    trips = db.execute(
        select(TripRecord).where(TripRecord.status == "ACTIVE").order_by(desc(TripRecord.id))
    ).scalars().all()
    return {
        "trips": [
            {
                "trip_id": t.trip_id,
                "truck_id": t.truck_id,
                "pre_load_kg": t.pre_load_kg,
                "dumpsite_id": t.dumpsite_id,
                "status": t.status,
                "started_at": t.started_at,
            }
            for t in trips
        ]
    }


@app.post("/api/telemetry")
async def ingest_telemetry(
    payload: TelemetryIngestRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest vehicle GPS/weight/tailgate telemetry and evaluate smart compliance alerts."""
    active_trip: Optional[TripRecord] = None
    if payload.trip_id:
        active_trip = db.execute(
            select(TripRecord).where(TripRecord.trip_id == payload.trip_id)
        ).scalar_one_or_none()
    if active_trip is None:
        active_trip = db.execute(
            select(TripRecord)
            .where(TripRecord.truck_id == payload.truck_id, TripRecord.status == "ACTIVE")
            .order_by(desc(TripRecord.id))
        ).scalar_one_or_none()

    pre_load_kg = payload.pre_load_kg or (active_trip.pre_load_kg if active_trip else None)
    dumpsite_id = active_trip.dumpsite_id if active_trip else None

    geo_result = await clients.check_geo_location(
        lat=payload.lat,
        lng=payload.lng,
        dumpsite_id=dumpsite_id,
        speed_kmh=payload.speed_kmh,
    )

    ts = payload.timestamp or _utc_iso()
    telemetry = TelemetryRecord(
        truck_id=payload.truck_id,
        trip_id=payload.trip_id or (active_trip.trip_id if active_trip else None),
        lat=payload.lat,
        lng=payload.lng,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        pre_load_kg=pre_load_kg,
        current_load_kg=payload.current_load_kg,
        tailgate_open=payload.tailgate_open,
        exit_fall_detected=payload.exit_fall_detected,
        geo_zone_status=geo_result["zone_name"],
        timestamp=ts,
    )
    db.add(telemetry)
    db.commit()
    db.refresh(telemetry)

    fired_alerts: List[AlertResponse] = []

    if payload.exit_fall_detected:
        rec = await _create_and_broadcast_alert(
            db,
            alert_type="WASTE_FALL_DETECTED",
            severity="CRITICAL",
            source="vehicle-iot",
            truck_id=payload.truck_id,
            trip_id=telemetry.trip_id,
            message=f"Waste fall / open tailgate detected on {payload.truck_id} at ({payload.lat:.4f}, {payload.lng:.4f})",
            metadata={"lat": payload.lat, "lng": payload.lng, "speed_kmh": payload.speed_kmh},
            live_weight_kg=payload.current_load_kg,
        )
        fired_alerts.append(_serialize_alert(rec))

    if pre_load_kg and pre_load_kg > 0 and not geo_result["authorized"]:
        variance_ratio = abs(payload.current_load_kg - pre_load_kg) / pre_load_kg
        if variance_ratio > settings.weight_variance_threshold:
            rec = await _create_and_broadcast_alert(
                db,
                alert_type="WEIGHT_VARIANCE_ALERT",
                severity="HIGH",
                source="vehicle-iot",
                truck_id=payload.truck_id,
                trip_id=telemetry.trip_id,
                message=(
                    f"{payload.truck_id} load variance {variance_ratio * 100:.1f}% "
                    f"(pre={pre_load_kg:.1f}kg, now={payload.current_load_kg:.1f}kg) outside authorized dumpsite"
                ),
                metadata={
                    "pre_load_kg": pre_load_kg,
                    "current_load_kg": payload.current_load_kg,
                    "variance_pct": round(variance_ratio * 100.0, 2),
                    "zone_name": geo_result["zone_name"],
                },
                live_weight_kg=payload.current_load_kg,
            )
            fired_alerts.append(_serialize_alert(rec))

    if geo_result["unauthorized_stop"] or payload.alert_type == "ILLEGAL_DUMPING_STOP":
        rec = await _create_and_broadcast_alert(
            db,
            alert_type="UNAUTHORIZED_STOP_ALERT",
            severity="HIGH",
            source="geo-service",
            truck_id=payload.truck_id,
            trip_id=telemetry.trip_id,
            message=f"Unauthorized stop / potential illegal dumping by {payload.truck_id} at ({payload.lat:.4f}, {payload.lng:.4f})",
            metadata={"lat": payload.lat, "lng": payload.lng, "zone_name": geo_result["zone_name"]},
            live_weight_kg=payload.current_load_kg,
        )
        fired_alerts.append(_serialize_alert(rec))

    return {
        "status": "ok",
        "telemetry_id": telemetry.id,
        "geo": geo_result,
        "alerts_triggered": [a.model_dump() for a in fired_alerts],
    }


@app.get("/api/geo/sites")
async def get_geo_sites(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Proxy and cache Member 4's population-density dumpsite recommendations."""
    sites_payload = await clients.get_geo_sites()
    recent_alerts = db.execute(
        select(AlertRecord).order_by(desc(AlertRecord.id)).limit(20)
    ).scalars().all()
    return {
        **sites_payload,
        "alerts": [_serialize_alert(a).model_dump() for a in recent_alerts],
    }


@app.get("/api/alerts")
def list_alerts(
    acknowledged: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return compliance, safety, and bin-capacity alerts ordered newest-first."""
    stmt = select(AlertRecord)
    if acknowledged is not None:
        stmt = stmt.where(AlertRecord.acknowledged == acknowledged)
    rows = db.execute(stmt.order_by(desc(AlertRecord.id)).limit(limit)).scalars().all()
    return {
        "alerts": [_serialize_alert(r).model_dump() for r in rows],
        "count": len(rows),
    }


@app.post("/api/alerts/{alert_id}/acknowledge", response_model=AcknowledgeResponse)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)) -> AcknowledgeResponse:
    """Mark an alert as acknowledged by an operator."""
    record = db.get(AlertRecord, alert_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    record.acknowledged = True
    record.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(record)
    return AcknowledgeResponse(status="acknowledged", alert=_serialize_alert(record))


if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=False)
