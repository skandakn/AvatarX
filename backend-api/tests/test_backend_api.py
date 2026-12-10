"""End-to-end API, WebSocket, and seed tests for AvatarX backend-api."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

import database  # noqa: E402
import main as backend_main  # noqa: E402
import seed_demo  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    db_path = tmp_path / "test_avatarx.db"
    test_engine = database.build_engine(f"sqlite:///{db_path.as_posix()}")
    TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)

    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(seed_demo, "SessionLocal", TestSessionLocal)

    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    backend_main.app.dependency_overrides[database.get_db] = _override_get_db
    backend_main.app.dependency_overrides[backend_main.get_db] = _override_get_db
    database.init_db(target_engine=test_engine)

    # Clear sites cache between tests
    backend_main.clients._sites_cache = None
    backend_main.clients._sites_cache_expires = 0.0

    with TestClient(backend_main.app) as tc:
        yield tc

    backend_main.app.dependency_overrides.clear()
    test_engine.dispose()


def test_health_and_staff_upload_fallback(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    async def _mock_classify(image_bytes: bytes, filename: str, content_type: str):
        return {
            "waste_class": "syringe",
            "confidence": 0.95,
            "bin_color": "WHITE",
            "servo_angle": 125,
            "disposal_guide": "Drop in WHITE sharps container.",
            "detections": [{"label": "syringe", "confidence": 0.95, "bin_color": "WHITE", "bbox": [1, 2, 3, 4]}],
            "vision_source": "live",
        }

    monkeypatch.setattr(backend_main.clients, "classify_waste_image", _mock_classify)
    up = client.post(
        "/api/staff/upload-waste",
        files={"file": ("syringe.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert up.status_code == 200
    body = up.json()
    assert body["waste_class"] == "syringe"
    assert body["bin_color"] == "WHITE"
    assert body["servo_angle"] == 125
    assert body["record_id"] >= 1


def test_scanner_events_and_bin_full_alert_websocket(client: TestClient) -> None:
    with client.websocket_connect("/ws/alerts") as ws:
        ok_event = client.post(
            "/api/scanner/events",
            json={
                "station_id": "ROLLER-01",
                "item_label": "plastic_bottle",
                "confidence": 0.92,
                "bin_color": "RED",
                "servo_angle": 80,
                "bin_fill_pct": 42.5,
                "timestamp": "2026-12-10T10:05:00+00:00",
            },
        )
        assert ok_event.status_code == 201
        assert ok_event.json()["alert"] is None

        full_event = client.post(
            "/api/scanner/events",
            json={
                "station_id": "ROLLER-01",
                "item_label": "surgical_mask",
                "confidence": 0.94,
                "bin_color": "YELLOW",
                "servo_angle": 35,
                "bin_fill_pct": 89.0,
                "timestamp": "2026-12-10T10:06:00+00:00",
            },
        )
        assert full_event.status_code == 201
        assert full_event.json()["alert"]["alert_type"] == "BIN_FULL_ALERT"

        ws_msg = ws.receive_json()
        assert ws_msg["type"] == "BIN_FULL_ALERT"
        assert ws_msg["station_id"] == "ROLLER-01"

    listed = client.get("/api/scanner/events")
    assert listed.status_code == 200
    data = listed.json()
    assert len(data["events"]) == 2
    assert data["bin_levels"]["YELLOW"] == 89.0
    assert data["bin_levels"]["RED"] == 42.5


def test_trips_telemetry_alerts_and_acknowledge(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    trip_resp = client.post(
        "/api/trips/start",
        json={
            "trip_id": "TRIP-101",
            "truck_id": "VAN-01",
            "pre_load_kg": 150.0,
            "dumpsite_id": "SITE-01",
        },
    )
    assert trip_resp.status_code == 201

    active = client.get("/api/trips/active")
    assert active.status_code == 200
    assert len(active.json()["trips"]) == 1
    assert active.json()["trips"][0]["trip_id"] == "TRIP-101"

    async def _mock_geo_outside(lat: float, lng: float, dumpsite_id: str | None = None, speed_kmh: float = 0.0):
        return {
            "authorized": False,
            "unauthorized_stop": False,
            "zone_name": "IN_TRANSIT",
            "distance_to_site_m": 4200.0,
            "geo_source": "live",
        }

    monkeypatch.setattr(backend_main.clients, "check_geo_location", _mock_geo_outside)

    with client.websocket_connect("/ws/alerts") as ws:
        tel = client.post(
            "/api/telemetry",
            json={
                "truck_id": "VAN-01",
                "trip_id": "TRIP-101",
                "lat": 12.9788,
                "lng": 77.6031,
                "speed_kmh": 26.5,
                "heading": 90.0,
                "current_load_kg": 140.0,  # 6.7% variance > 3%
                "tailgate_open": True,
                "exit_fall_detected": True,
            },
        )
        assert tel.status_code == 200
        triggered_types = {a["alert_type"] for a in tel.json()["alerts_triggered"]}
        assert triggered_types == {"WASTE_FALL_DETECTED", "WEIGHT_VARIANCE_ALERT"}

        msg1 = ws.receive_json()
        msg2 = ws.receive_json()
        assert {msg1["type"], msg2["type"]} == {"WASTE_FALL_DETECTED", "WEIGHT_VARIANCE_ALERT"}
        assert msg1["live_weight_kg"] == 140.0

    alerts_resp = client.get("/api/alerts?acknowledged=false")
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()["alerts"]
    assert len(alerts) == 2

    ack = client.post(f"/api/alerts/{alerts[0]['id']}/acknowledge")
    assert ack.status_code == 200
    assert ack.json()["alert"]["acknowledged"] is True


def test_geo_sites_proxy_and_seed_demo(client: TestClient) -> None:
    sites_resp = client.get("/api/geo/sites")
    assert sites_resp.status_code == 200
    assert len(sites_resp.json()["sites"]) >= 1
    assert sites_resp.json()["cached"] is False

    cached_resp = client.get("/api/geo/sites")
    assert cached_resp.status_code == 200
    assert cached_resp.json()["cached"] is True

    seed_demo.seed()
    assert len(client.get("/api/trips/active").json()["trips"]) == 2
    assert len(client.get("/api/alerts").json()["alerts"]) >= 2
