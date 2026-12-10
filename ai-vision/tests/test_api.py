"""Automated API and WebSocket tests for AvatarX ai-vision."""

import base64
from pathlib import Path
from typing import Dict

import pytest
from fastapi.testclient import TestClient

from generate_samples import SAMPLES_DIR, generate_all
from main import app


@pytest.fixture(scope="session", autouse=True)
def ensure_samples() -> None:
    if not SAMPLES_DIR.exists() or not any(SAMPLES_DIR.glob("*.jpg")):
        generate_all()


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "ai-vision"
    assert data["port"] == 8001
    assert set(data["bins"].keys()) == {"YELLOW", "RED", "WHITE", "BLUE", "GREEN"}


@pytest.mark.parametrize(
    "filename,expected_bin,expected_angle",
    [
        ("sample_yellow_blooded_cotton.jpg", "YELLOW", 35),
        ("sample_yellow_mask.jpg", "YELLOW", 35),
        ("sample_red_iv_tube.jpg", "RED", 80),
        ("sample_white_syringe.jpg", "WHITE", 125),
        ("sample_blue_vial.jpg", "BLUE", 160),
        ("sample_green_organic.jpg", "GREEN", 10),
    ],
)
def test_classify_sample_images(
    client: TestClient, filename: str, expected_bin: str, expected_angle: int
) -> None:
    sample_path = Path(SAMPLES_DIR) / filename
    with sample_path.open("rb") as f:
        resp = client.post(
            "/api/vision/classify",
            files={"file": (filename, f, "image/jpeg")},
        )

    assert resp.status_code == 200
    body: Dict = resp.json()
    assert body["primary_bin"] == expected_bin
    assert body["primary_servo_angle"] == expected_angle
    assert len(body["items"]) >= 1
    assert body["annotated_image_base64"].startswith("data:image/jpeg;base64,")

    first = body["items"][0]
    assert first["bin_color"] == expected_bin
    assert first["servo_angle"] == expected_angle
    assert len(first["bbox"]) == 4
    assert first["disposal_instruction"]


@pytest.mark.parametrize(
    "filename,expected_bin",
    [
        ("sample_yellow_blooded_cotton.jpg", "YELLOW"),
        ("sample_yellow_mask.jpg", "YELLOW"),
        ("sample_red_iv_tube.jpg", "RED"),
        ("sample_white_syringe.jpg", "WHITE"),
        ("sample_blue_vial.jpg", "BLUE"),
        ("sample_green_organic.jpg", "GREEN"),
    ],
)
def test_classify_visual_without_filename_hint(
    client: TestClient, filename: str, expected_bin: str
) -> None:
    """Ensure heuristic CV classifies visual features accurately with generic camera filenames."""
    sample_path = Path(SAMPLES_DIR) / filename
    with sample_path.open("rb") as f:
        resp = client.post(
            "/api/vision/classify",
            files={"file": ("cam_frame.jpg", f, "image/jpeg")},
        )
    assert resp.status_code == 200
    assert resp.json()["primary_bin"] == expected_bin


def test_websocket_scanner_binary_and_json(client: TestClient) -> None:
    sample_bytes = (Path(SAMPLES_DIR) / "sample_white_syringe.jpg").read_bytes()

    with client.websocket_connect("/ws/scanner") as ws:
        # 1. Binary JPEG frame (from OpenCV / Pi camera)
        ws.send_bytes(sample_bytes)
        res_bin = ws.receive_json()
        assert "items" in res_bin
        assert res_bin["station_id"] == "ROLLER-01"
        assert res_bin["primary_bin"] in {"YELLOW", "RED", "WHITE", "BLUE", "GREEN"}

        # 2. JSON base64 frame (from React / browser canvas)
        b64 = base64.b64encode(sample_bytes).decode("ascii")
        ws.send_json(
            {
                "frame_base64": f"data:image/jpeg;base64,{b64}",
                "station_id": "ROLLER-02",
                "filename": "sample_white_syringe.jpg",
            }
        )
        res_json = ws.receive_json()
        assert res_json["station_id"] == "ROLLER-02"
        assert res_json["primary_bin"] == "WHITE"
        assert res_json["primary_servo_angle"] == 125
