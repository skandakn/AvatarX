"""Configuration management for the AvatarX roller conveyor scanner."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv

MODULE_DIR = Path(__file__).resolve().parent

DEFAULT_BIN_ANGLES: Dict[str, int] = {
    "GREEN": 10,
    "YELLOW": 35,
    "RED": 80,
    "WHITE": 125,
    "BLUE": 160,
}


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


def _parse_int(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    return int(value.strip())


def _parse_float(value: str | None, default: float) -> float:
    if value is None or not value.strip():
        return default
    return float(value.strip())


def _resolve_path(raw: str | None, default_rel: str) -> Path:
    path = Path(raw.strip()) if raw and raw.strip() else Path(default_rel)
    if not path.is_absolute():
        return (MODULE_DIR / path).resolve()
    return path


@dataclass(frozen=True)
class RollerConfig:
    """Typed runtime configuration loaded from `.env` and environment variables."""

    simulation_mode: bool = True
    station_id: str = "ROLLER-01"

    vision_api_url: str = "http://localhost:8001/api/vision/classify"
    vision_file_field: str = "file"
    vision_timeout_seconds: float = 3.0
    vision_mock_fallback: bool = True

    backend_events_url: str = "http://localhost:8000/api/scanner/events"
    backend_timeout_seconds: float = 2.0

    sim_interval_seconds: float = 3.0
    sim_cycle_samples: bool = True
    sim_watch_dir: Path = field(default_factory=lambda: (MODULE_DIR / "watch_drop").resolve())
    sim_samples_dir: Path = field(default_factory=lambda: (MODULE_DIR / "sample_images").resolve())
    sim_push_hold_seconds: float = 0.6
    sim_auto_empty_at_pct: float = 98.0
    bin_alert_threshold_pct: float = 85.0

    driver_backend: str = "auto"
    camera_index: int = 0
    camera_warmup_frames: int = 3
    hardware_trigger_mode: str = "serial"
    serial_port: str = "COM3"
    serial_baud: int = 115200
    serial_timeout_seconds: float = 4.0

    pi_ir_sensor_pin: int = 17
    pi_servo_pin: int = 26
    pi_ultrasonic_trig_pin: int = 23
    pi_ultrasonic_echo_pin: int = 24

    servo_home_angle: int = 90
    bin_angles: Dict[str, int] = field(default_factory=lambda: dict(DEFAULT_BIN_ANGLES))
    bin_empty_distance_cm: float = 45.0
    bin_full_distance_cm: float = 5.0

    @classmethod
    def from_env(cls, env_file: Path | str | None = None, override_env: bool = False) -> "RollerConfig":
        """Load configuration from `.env` (if present) and process environment."""
        if env_file is not None:
            env_path = Path(env_file)
            if env_path.exists():
                load_dotenv(env_path, override=override_env)
        else:
            default_env = MODULE_DIR / ".env"
            if default_env.exists():
                load_dotenv(default_env, override=override_env)

        sim_mode = _parse_bool(os.getenv("SIMULATION_MODE"), True)
        bin_angles = {
            "GREEN": _parse_int(os.getenv("BIN_ANGLE_GREEN"), DEFAULT_BIN_ANGLES["GREEN"]),
            "YELLOW": _parse_int(os.getenv("BIN_ANGLE_YELLOW"), DEFAULT_BIN_ANGLES["YELLOW"]),
            "RED": _parse_int(os.getenv("BIN_ANGLE_RED"), DEFAULT_BIN_ANGLES["RED"]),
            "WHITE": _parse_int(os.getenv("BIN_ANGLE_WHITE"), DEFAULT_BIN_ANGLES["WHITE"]),
            "BLUE": _parse_int(os.getenv("BIN_ANGLE_BLUE"), DEFAULT_BIN_ANGLES["BLUE"]),
        }

        return cls(
            simulation_mode=sim_mode,
            station_id=(os.getenv("STATION_ID") or "ROLLER-01").strip(),
            vision_api_url=(os.getenv("VISION_API_URL") or "http://localhost:8001/api/vision/classify").strip(),
            vision_file_field=(os.getenv("VISION_FILE_FIELD") or "file").strip(),
            vision_timeout_seconds=max(0.2, _parse_float(os.getenv("VISION_TIMEOUT_SECONDS"), 3.0)),
            vision_mock_fallback=_parse_bool(os.getenv("VISION_MOCK_FALLBACK"), sim_mode),
            backend_events_url=(os.getenv("BACKEND_EVENTS_URL") or "http://localhost:8000/api/scanner/events").strip(),
            backend_timeout_seconds=max(0.2, _parse_float(os.getenv("BACKEND_TIMEOUT_SECONDS"), 2.0)),
            sim_interval_seconds=max(0.1, _parse_float(os.getenv("SIM_INTERVAL_SECONDS"), 3.0)),
            sim_cycle_samples=_parse_bool(os.getenv("SIM_CYCLE_SAMPLES"), True),
            sim_watch_dir=_resolve_path(os.getenv("SIM_WATCH_DIR"), "watch_drop"),
            sim_samples_dir=_resolve_path(os.getenv("SIM_SAMPLES_DIR"), "sample_images"),
            sim_push_hold_seconds=max(0.0, _parse_float(os.getenv("SIM_PUSH_HOLD_SECONDS"), 0.6)),
            sim_auto_empty_at_pct=min(100.0, max(50.0, _parse_float(os.getenv("SIM_AUTO_EMPTY_AT_PCT"), 98.0))),
            bin_alert_threshold_pct=min(100.0, max(10.0, _parse_float(os.getenv("BIN_ALERT_THRESHOLD_PCT"), 85.0))),
            driver_backend=(os.getenv("DRIVER_BACKEND") or "auto").strip().lower(),
            camera_index=_parse_int(os.getenv("CAMERA_INDEX"), 0),
            camera_warmup_frames=max(1, _parse_int(os.getenv("CAMERA_WARMUP_FRAMES"), 3)),
            hardware_trigger_mode=(os.getenv("HARDWARE_TRIGGER_MODE") or "serial").strip().lower(),
            serial_port=(os.getenv("SERIAL_PORT") or "COM3").strip(),
            serial_baud=_parse_int(os.getenv("SERIAL_BAUD"), 115200),
            serial_timeout_seconds=max(0.5, _parse_float(os.getenv("SERIAL_TIMEOUT_SECONDS"), 4.0)),
            pi_ir_sensor_pin=_parse_int(os.getenv("PI_IR_SENSOR_PIN"), 17),
            pi_servo_pin=_parse_int(os.getenv("PI_SERVO_PIN"), 26),
            pi_ultrasonic_trig_pin=_parse_int(os.getenv("PI_ULTRASONIC_TRIG_PIN"), 23),
            pi_ultrasonic_echo_pin=_parse_int(os.getenv("PI_ULTRASONIC_ECHO_PIN"), 24),
            servo_home_angle=_parse_int(os.getenv("SERVO_HOME_ANGLE"), 90),
            bin_angles=bin_angles,
            bin_empty_distance_cm=max(5.0, _parse_float(os.getenv("BIN_EMPTY_DISTANCE_CM"), 45.0)),
            bin_full_distance_cm=max(1.0, _parse_float(os.getenv("BIN_FULL_DISTANCE_CM"), 5.0)),
        )
