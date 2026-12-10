"""Unit and end-to-end integration tests for roller-iot."""

from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

import pytest

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from backend_client import BackendClient, ScannerEvent  # noqa: E402
from config import RollerConfig  # noqa: E402
from hardware import (  # noqa: E402
    Esp32SerialDriver,
    FolderSimulatorCameraSource,
    RaspberryPiGpioDriver,
    SimulatorDriver,
    angle_to_duty_cycle,
    distance_to_fill_pct,
)
from roller_controller import BeltState, RollerController, main  # noqa: E402
from vision_client import VisionClient, mock_classify  # noqa: E402


class _FakeSerial:
    """In-memory pyserial stand-in for testing ESP32 protocol handling."""

    def __init__(self, responses: List[bytes]) -> None:
        self._responses = list(responses)
        self.written: List[str] = []
        self.closed = False

    def write(self, data: bytes) -> int:
        self.written.append(data.decode("utf-8"))
        return len(data)

    def flush(self) -> None:
        return None

    def readline(self) -> bytes:
        if self._responses:
            return self._responses.pop(0)
        return b""

    def close(self) -> None:
        self.closed = True


def _make_sample_png(path: Path) -> None:
    from PIL import Image

    img = Image.new("RGB", (64, 64), color=(30, 144, 255))
    img.save(path, format="JPEG")


def test_config_loads_simulation_mode_from_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("SIMULATION_MODE", "STATION_ID", "BIN_ANGLE_YELLOW"):
        monkeypatch.delenv(key, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SIMULATION_MODE=false\nSTATION_ID=ROLLER-99\nBIN_ANGLE_YELLOW=42\n",
        encoding="utf-8",
    )
    cfg = RollerConfig.from_env(env_file=env_file, override_env=True)
    assert cfg.simulation_mode is False
    assert cfg.station_id == "ROLLER-99"
    assert cfg.bin_angles["YELLOW"] == 42


def test_hardware_math_helpers() -> None:
    assert distance_to_fill_pct(45.0, empty_cm=45.0, full_cm=5.0) == 0.0
    assert distance_to_fill_pct(5.0, empty_cm=45.0, full_cm=5.0) == 100.0
    assert distance_to_fill_pct(25.0, empty_cm=45.0, full_cm=5.0) == 50.0
    assert distance_to_fill_pct(2.0, empty_cm=45.0, full_cm=5.0) == 100.0
    assert distance_to_fill_pct(60.0, empty_cm=45.0, full_cm=5.0) == 0.0

    assert angle_to_duty_cycle(0.0, max_angle=180.0) == 2.5
    assert angle_to_duty_cycle(90.0, max_angle=180.0) == 7.5
    assert angle_to_duty_cycle(180.0, max_angle=180.0) == 12.5


def test_watch_dir_prioritizes_new_drop_before_cycling_samples(tmp_path: Path) -> None:
    watch = tmp_path / "watch"
    samples = tmp_path / "samples"
    watch.mkdir()
    samples.mkdir()
    _make_sample_png(samples / "apple_core.jpg")
    _make_sample_png(watch / "surgical_mask.jpg")

    source = FolderSimulatorCameraSource(watch_dir=watch, samples_dir=samples, cycle_samples=True)
    first = source.capture()
    second = source.capture()

    assert first is not None and first.origin == "watch_drop" and first.filename == "surgical_mask.jpg"
    assert second is not None and second.origin == "sample_cycle" and second.filename == "apple_core.jpg"


def test_mock_classifier_maps_expected_bins() -> None:
    angles = {"GREEN": 10, "YELLOW": 35, "RED": 80, "WHITE": 125, "BLUE": 160}
    res_yellow = mock_classify(b"abc", "surgical_mask.jpg", angles)
    res_red = mock_classify(b"def", "plastic_bottle.jpg", angles)
    res_white = mock_classify(b"ghi", "medical_syringe.jpg", angles)
    res_blue = mock_classify(b"jkl", "glass_vial.jpg", angles)
    res_green = mock_classify(b"mno", "apple_core.jpg", angles)

    assert res_yellow.bin_color == "YELLOW" and res_yellow.servo_angle == 35
    assert res_red.bin_color == "RED" and res_red.servo_angle == 80
    assert res_white.bin_color == "WHITE" and res_white.servo_angle == 125
    assert res_blue.bin_color == "BLUE" and res_blue.servo_angle == 160
    assert res_green.bin_color == "GREEN" and res_green.servo_angle == 10


def test_esp32_serial_driver_protocol() -> None:
    cfg = RollerConfig(simulation_mode=False, serial_timeout_seconds=1.0)
    fake_serial = _FakeSerial(
        responses=[
            b'{"event":"ITEM_DETECTED","ir_triggered":true,"timestamp_ms":101}\n',
            b'{"event":"DIVERTED","bin_color":"YELLOW","servo_angle":35,"distance_cm":28.0,"bin_fill_pct":42.5}\n',
        ]
    )
    driver = Esp32SerialDriver(cfg, serial_conn=fake_serial)
    assert driver.wait_for_trigger(timeout_seconds=0.5) is True
    fill = driver.divert("YELLOW", 35)
    assert fill == 42.5
    assert "DIVERT 35 YELLOW\n" in fake_serial.written
    driver.close()
    assert "HOME\n" in fake_serial.written
    assert fake_serial.closed is True


def test_controller_state_machine_and_payload_contract(tmp_path: Path) -> None:
    received_events: List[Dict[str, Any]] = []
    vision_calls: List[bytes] = []

    class _MockHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            if self.path == "/api/vision/classify":
                vision_calls.append(body)
                # Exercise Member 1's exact ClassifyResponse contract
                payload = json.dumps(
                    {
                        "request_id": "req-123",
                        "engine": "yolov8",
                        "inference_ms": 14.2,
                        "image_size": {"width": 64, "height": 64},
                        "primary_bin": "YELLOW",
                        "primary_servo_angle": 35,
                        "primary_disposal_instruction": "Deposit in YELLOW biohazard bag.",
                        "items": [
                            {
                                "label": "surgical_mask",
                                "raw_class": "mask",
                                "confidence": 0.92,
                                "bbox": [10, 10, 50, 50],
                                "bin_color": "YELLOW",
                                "servo_angle": 35,
                                "category": "Infectious & Blood-Contaminated Waste",
                                "disposal_instruction": "Deposit in YELLOW biohazard bag.",
                            }
                        ],
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)
            elif self.path == "/api/scanner/events":
                received_events.append(json.loads(body.decode("utf-8")))
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"accepted"}')
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), _MockHandler)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        samples = tmp_path / "samples"
        watch = tmp_path / "watch"
        samples.mkdir()
        _make_sample_png(samples / "sample_item.jpg")

        cfg = RollerConfig(
            simulation_mode=True,
            station_id="ROLLER-01",
            vision_api_url=f"http://127.0.0.1:{port}/api/vision/classify",
            backend_events_url=f"http://127.0.0.1:{port}/api/scanner/events",
            sim_watch_dir=watch,
            sim_samples_dir=samples,
            sim_push_hold_seconds=0.0,
        )

        transitions: List[tuple[str, str]] = []
        controller = RollerController(
            config=cfg,
            camera=FolderSimulatorCameraSource(watch, samples),
            driver=SimulatorDriver(cfg, initial_fills={"YELLOW": 38.0, "BLUE": 20.0, "GREEN": 15.0, "RED": 10.0}),
            vision=VisionClient(cfg),
            backend=BackendClient(cfg),
            on_state_change=lambda prev, nxt: transitions.append((prev, nxt)),
        )
        report = controller.run_cycle()
        controller.close()

        assert report is not None
        assert transitions == [
            (BeltState.IDLE.value, BeltState.SCANNING.value),
            (BeltState.SCANNING.value, "PUSHING_TO_YELLOW"),
            ("PUSHING_TO_YELLOW", BeltState.IDLE.value),
        ]
        assert len(vision_calls) == 1
        assert len(received_events) == 1
        ev = received_events[0]
        assert set(ev.keys()) == {
            "station_id",
            "item_label",
            "confidence",
            "bin_color",
            "servo_angle",
            "bin_fill_pct",
            "timestamp",
        }
        assert ev["station_id"] == "ROLLER-01"
        assert ev["item_label"] == "surgical_mask"
        assert ev["confidence"] == 0.92
        assert ev["bin_color"] == "YELLOW"
        assert ev["servo_angle"] == 35
        assert ev["bin_fill_pct"] == 42.5
    finally:
        server.shutdown()
        server.server_close()


def test_cli_once_runs_without_servers(tmp_path: Path) -> None:
    samples = tmp_path / "samples"
    watch = tmp_path / "watch"
    samples.mkdir()
    _make_sample_png(samples / "battery_pack.jpg")

    rc = main(
        [
            "--sim",
            "--once",
            "--no-keyboard",
            "--samples-dir",
            str(samples),
            "--watch-dir",
            str(watch),
            "--vision-url",
            "http://127.0.0.1:59991/api/vision/classify",
            "--backend-url",
            "http://127.0.0.1:59992/api/scanner/events",
            "--interval",
            "0.05",
        ]
    )
    assert rc == 0


def test_raspberry_pi_gpio_driver_with_mock_gpio(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakePWM:
        def __init__(self, pin: int, freq: int) -> None:
            self.pin = pin
            self.freq = freq
            self.duties: List[float] = []
            self.stopped = False

        def start(self, duty: float) -> None:
            self.duties.append(duty)

        def ChangeDutyCycle(self, duty: float) -> None:
            self.duties.append(duty)

        def stop(self) -> None:
            self.stopped = True

    class _FakeGPIO:
        BCM = 11
        IN = 1
        OUT = 0
        PUD_UP = 22

        def __init__(self) -> None:
            self.cleaned = False
            self._echo_reads = [0, 1, 0]
            self.pwm_instances: List[_FakePWM] = []

        def setmode(self, mode: int) -> None:
            return None

        def setup(self, pin: int, mode: int, pull_up_down: int | None = None) -> None:
            return None

        def output(self, pin: int, value: bool) -> None:
            return None

        def input(self, pin: int) -> int:
            if pin == 17:
                return 0  # IR active-LOW triggered
            if self._echo_reads:
                return self._echo_reads.pop(0)
            return 0

        def PWM(self, pin: int, freq: int) -> _FakePWM:
            pwm = _FakePWM(pin, freq)
            self.pwm_instances.append(pwm)
            return pwm

        def cleanup(self) -> None:
            self.cleaned = True

    monkeypatch.setattr(time, "sleep", lambda _s: None)
    fake_gpio = _FakeGPIO()
    cfg = RollerConfig(simulation_mode=False, driver_backend="gpio")
    driver = RaspberryPiGpioDriver(cfg, gpio_module=fake_gpio)
    assert driver.wait_for_trigger(timeout_seconds=0.1) is True
    fill = driver.divert("YELLOW", 35)
    assert 0.0 <= fill <= 100.0
    assert any(abs(d - angle_to_duty_cycle(35)) < 1e-4 for d in fake_gpio.pwm_instances[0].duties)
    driver.close()
    assert fake_gpio.pwm_instances[0].stopped is True
    assert fake_gpio.cleaned is True

