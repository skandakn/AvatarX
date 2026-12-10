"""Hardware abstraction layer for camera capture, diverter actuation, and bin ultrasonic sensors."""

from __future__ import annotations

import json
import logging
import mimetypes
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from config import RollerConfig

LOGGER = logging.getLogger("roller_iot.hardware")

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def distance_to_fill_pct(distance_cm: float, empty_cm: float = 45.0, full_cm: float = 5.0) -> float:
    """Convert HC-SR04 top-mounted distance (cm) into clamped bin fill percentage [0.0, 100.0]."""
    span = max(1.0, empty_cm - full_cm)
    pct = ((empty_cm - distance_cm) / span) * 100.0
    return round(max(0.0, min(100.0, pct)), 1)


def angle_to_duty_cycle(angle: float, max_angle: float = 180.0) -> float:
    """Convert servo angle to 50 Hz PWM duty cycle (0.5 ms -> 2.5%, 2.5 ms -> 12.5%)."""
    clamped = max(0.0, min(max_angle, float(angle)))
    pulse_ms = 0.5 + (clamped / max_angle) * 2.0
    return round((pulse_ms / 20.0) * 100.0, 4)


@dataclass(frozen=True)
class CapturedFrame:
    """Image payload plus metadata obtained from a camera or watched folder."""

    image_bytes: bytes
    filename: str
    mime_type: str
    origin: str  # "camera" | "watch_drop" | "sample_cycle"


class BaseCameraSource(ABC):
    """Interface for capturing frames in hardware or simulator mode."""

    @abstractmethod
    def capture(self) -> Optional[CapturedFrame]:
        """Acquire the next frame to classify, or None if unavailable."""

    def close(self) -> None:
        return None


class OpenCVCameraSource(BaseCameraSource):
    """Captures frames from a USB webcam or Pi Camera device via OpenCV."""

    def __init__(self, camera_index: int = 0, warmup_frames: int = 3) -> None:
        import cv2  # Lazy import so headless environments don't need camera drivers

        self._cv2 = cv2
        self._warmup_frames = warmup_frames
        self._cap = cv2.VideoCapture(camera_index)
        if not self._cap.isOpened():
            raise RuntimeError(f"Unable to open camera index {camera_index}")

    def capture(self) -> Optional[CapturedFrame]:
        frame = None
        for _ in range(self._warmup_frames):
            ok, candidate = self._cap.read()
            if ok and candidate is not None:
                frame = candidate
        if frame is None:
            return None
        ok, encoded = self._cv2.imencode(".jpg", frame)
        if not ok:
            return None
        return CapturedFrame(
            image_bytes=encoded.tobytes(),
            filename="camera_capture.jpg",
            mime_type="image/jpeg",
            origin="camera",
        )

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()


class FolderSimulatorCameraSource(BaseCameraSource):
    """Watches a drop folder for new images and cycles through sample waste images."""

    def __init__(self, watch_dir: Path, samples_dir: Path, cycle_samples: bool = True) -> None:
        self._watch_dir = watch_dir
        self._samples_dir = samples_dir
        self._cycle_samples = cycle_samples
        self._watch_dir.mkdir(parents=True, exist_ok=True)
        self._seen_watch_files: Set[Tuple[str, int]] = set()
        self._sample_index = 0

    def _list_images(self, directory: Path) -> List[Path]:
        if not directory.exists():
            return []
        return sorted(
            p for p in directory.iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )

    def _read_image(self, path: Path, origin: str) -> CapturedFrame:
        mime, _ = mimetypes.guess_type(str(path))
        return CapturedFrame(
            image_bytes=path.read_bytes(),
            filename=path.name,
            mime_type=mime or "image/jpeg",
            origin=origin,
        )

    def capture(self) -> Optional[CapturedFrame]:
        for path in self._list_images(self._watch_dir):
            signature = (path.name, path.stat().st_mtime_ns)
            if signature not in self._seen_watch_files:
                self._seen_watch_files.add(signature)
                return self._read_image(path, origin="watch_drop")

        if not self._cycle_samples:
            return None

        samples = self._list_images(self._samples_dir)
        if not samples:
            raise FileNotFoundError(
                f"No sample images found in {self._samples_dir}. "
                "Add waste images to sample_images/ or watch_drop/."
            )
        chosen = samples[self._sample_index % len(samples)]
        self._sample_index += 1
        return self._read_image(chosen, origin="sample_cycle")


class BaseActuatorDriver(ABC):
    """Hardware or simulated driver for trigger detection, servo actuation, and ultrasonic fill."""

    @abstractmethod
    def wait_for_trigger(self, timeout_seconds: float) -> bool:
        """Block up to timeout waiting for an item on the conveyor; return True if triggered."""

    @abstractmethod
    def divert(self, bin_color: str, servo_angle: int) -> float:
        """Move diverter arm to push item into `bin_color` and return updated bin fill (%)."""

    @abstractmethod
    def read_bin_fill_pct(self, bin_color: str) -> float:
        """Read current ultrasonic fill percentage for `bin_color`."""

    @abstractmethod
    def all_bin_fills(self) -> Dict[str, float]:
        """Return latest fill percentage across all bins."""

    def home(self) -> None:
        return None

    def close(self) -> None:
        return None


class SimulatorDriver(BaseActuatorDriver):
    """Zero-hardware diverter & ultrasonic bin fill simulator."""

    def __init__(self, config: RollerConfig, initial_fills: Optional[Dict[str, float]] = None) -> None:
        self._config = config
        self._fills: Dict[str, float] = dict(
            initial_fills
            or {
                "YELLOW": 38.0,
                "RED": 29.0,
                "WHITE": 14.0,
                "BLUE": 22.5,
                "GREEN": 31.0,
            }
        )
        self._increment_by_bin: Dict[str, float] = {
            "YELLOW": 4.5,
            "RED": 4.0,
            "WHITE": 3.0,
            "BLUE": 3.5,
            "GREEN": 4.2,
        }

    def wait_for_trigger(self, timeout_seconds: float) -> bool:
        return True

    def divert(self, bin_color: str, servo_angle: int) -> float:
        key = bin_color.strip().upper()
        if self._config.sim_push_hold_seconds > 0:
            time.sleep(self._config.sim_push_hold_seconds)
        current = self._fills.get(key, 0.0)
        step = self._increment_by_bin.get(key, 4.0)
        updated = round(min(100.0, current + step), 1)
        if updated >= self._config.sim_auto_empty_at_pct:
            LOGGER.info(
                "Simulated bin %s reached %.1f%% (>= %.1f%%); auto-emptying for continuous demo",
                key,
                updated,
                self._config.sim_auto_empty_at_pct,
            )
            updated = 5.0
        self._fills[key] = updated
        return updated

    def read_bin_fill_pct(self, bin_color: str) -> float:
        return self._fills.get(bin_color.strip().upper(), 0.0)

    def all_bin_fills(self) -> Dict[str, float]:
        return dict(self._fills)

    def empty_bins(self) -> None:
        for key in self._fills:
            self._fills[key] = 0.0


class Esp32SerialDriver(BaseActuatorDriver):
    """Drives the ESP32 `roller_diverter.ino` controller over USB serial."""

    def __init__(self, config: RollerConfig, serial_conn: Optional[object] = None) -> None:
        self._config = config
        self._fills: Dict[str, float] = {b: 0.0 for b in config.bin_angles}
        if serial_conn is not None:
            self._serial = serial_conn
        else:
            import serial  # pyserial

            self._serial = serial.Serial(
                port=config.serial_port,
                baudrate=config.serial_baud,
                timeout=0.25,
            )
            time.sleep(1.5)  # Allow ESP32 serial reset settle
            self._send_line("PING")
            self._read_matching_event({"PONG"}, timeout_seconds=1.5)

    def _send_line(self, command: str) -> None:
        payload = f"{command.strip()}\n".encode("utf-8")
        self._serial.write(payload)
        self._serial.flush()

    def _read_json_line(self) -> Optional[dict]:
        raw = self._serial.readline()
        if not raw:
            return None
        text = raw.decode("utf-8", "replace").strip()
        if not text.startswith("{"):
            return None
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None

    def _read_matching_event(self, event_names: Set[str], timeout_seconds: float) -> Optional[dict]:
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            msg = self._read_json_line()
            if not msg:
                continue
            event = str(msg.get("event", "")).upper()
            if event == "FILL_LEVELS":
                for key in self._fills:
                    if key in msg:
                        self._fills[key] = round(float(msg[key]), 1)
            if event in event_names:
                return msg
        return None

    def wait_for_trigger(self, timeout_seconds: float) -> bool:
        if self._config.hardware_trigger_mode == "continuous":
            return True
        msg = self._read_matching_event({"ITEM_DETECTED"}, timeout_seconds=timeout_seconds)
        return msg is not None

    def divert(self, bin_color: str, servo_angle: int) -> float:
        key = bin_color.strip().upper()
        self._send_line(f"DIVERT {int(servo_angle)} {key}")
        ack = self._read_matching_event({"DIVERTED"}, timeout_seconds=self._config.serial_timeout_seconds)
        if ack and "bin_fill_pct" in ack:
            fill = round(float(ack["bin_fill_pct"]), 1)
            self._fills[key] = fill
            return fill
        return self.read_bin_fill_pct(key)

    def read_bin_fill_pct(self, bin_color: str) -> float:
        key = bin_color.strip().upper()
        self._send_line(f"FILL {key}")
        msg = self._read_matching_event({"FILL_LEVELS"}, timeout_seconds=1.5)
        if msg and key in msg:
            fill = round(float(msg[key]), 1)
            self._fills[key] = fill
            return fill
        return self._fills.get(key, 0.0)

    def all_bin_fills(self) -> Dict[str, float]:
        return dict(self._fills)

    def home(self) -> None:
        self._send_line("HOME")

    def close(self) -> None:
        try:
            self.home()
        finally:
            if hasattr(self._serial, "close"):
                self._serial.close()


class RaspberryPiGpioDriver(BaseActuatorDriver):
    """Direct Raspberry Pi GPIO driver for IR trigger, 50Hz PWM servo, and HC-SR04 sensor."""

    def __init__(self, config: RollerConfig, gpio_module: Optional[object] = None) -> None:
        self._config = config
        if gpio_module is not None:
            self._gpio = gpio_module
        else:
            import RPi.GPIO as GPIO  # type: ignore

            self._gpio = GPIO

        self._fills: Dict[str, float] = {b: 0.0 for b in config.bin_angles}
        self._gpio.setmode(self._gpio.BCM)
        self._gpio.setup(config.pi_ir_sensor_pin, self._gpio.IN, pull_up_down=self._gpio.PUD_UP)
        self._gpio.setup(config.pi_servo_pin, self._gpio.OUT)
        self._gpio.setup(config.pi_ultrasonic_trig_pin, self._gpio.OUT)
        self._gpio.setup(config.pi_ultrasonic_echo_pin, self._gpio.IN)
        self._gpio.output(config.pi_ultrasonic_trig_pin, False)

        self._pwm = self._gpio.PWM(config.pi_servo_pin, 50)
        self._pwm.start(angle_to_duty_cycle(config.servo_home_angle))
        time.sleep(0.4)
        self._pwm.ChangeDutyCycle(0)

    def wait_for_trigger(self, timeout_seconds: float) -> bool:
        if self._config.hardware_trigger_mode == "continuous":
            return True
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if self._gpio.input(self._config.pi_ir_sensor_pin) == 0:
                time.sleep(0.05)  # Debounce
                if self._gpio.input(self._config.pi_ir_sensor_pin) == 0:
                    return True
            time.sleep(0.02)
        return False

    def _move_servo(self, angle: int, hold_seconds: float = 0.6) -> None:
        self._pwm.ChangeDutyCycle(angle_to_duty_cycle(angle))
        time.sleep(hold_seconds)
        self._pwm.ChangeDutyCycle(0)

    def divert(self, bin_color: str, servo_angle: int) -> float:
        key = bin_color.strip().upper()
        self._move_servo(servo_angle, hold_seconds=0.8)
        self._move_servo(self._config.servo_home_angle, hold_seconds=0.5)
        fill = self.read_bin_fill_pct(key)
        self._fills[key] = fill
        return fill

    def read_bin_fill_pct(self, bin_color: str) -> float:
        key = bin_color.strip().upper()
        trig = self._config.pi_ultrasonic_trig_pin
        echo = self._config.pi_ultrasonic_echo_pin

        self._gpio.output(trig, True)
        time.sleep(0.00001)
        self._gpio.output(trig, False)

        timeout_at = time.monotonic() + 0.03
        pulse_start = time.monotonic()
        while self._gpio.input(echo) == 0:
            pulse_start = time.monotonic()
            if pulse_start > timeout_at:
                return self._fills.get(key, 0.0)

        pulse_end = time.monotonic()
        timeout_at = pulse_end + 0.03
        while self._gpio.input(echo) == 1:
            pulse_end = time.monotonic()
            if pulse_end > timeout_at:
                return self._fills.get(key, 0.0)

        distance_cm = (pulse_end - pulse_start) * 17150.0
        fill = distance_to_fill_pct(
            distance_cm,
            empty_cm=self._config.bin_empty_distance_cm,
            full_cm=self._config.bin_full_distance_cm,
        )
        self._fills[key] = fill
        return fill

    def all_bin_fills(self) -> Dict[str, float]:
        return dict(self._fills)

    def home(self) -> None:
        self._move_servo(self._config.servo_home_angle, hold_seconds=0.4)

    def close(self) -> None:
        try:
            self._pwm.stop()
        finally:
            self._gpio.cleanup()


def build_hardware_driver(config: RollerConfig) -> BaseActuatorDriver:
    """Instantiate the configured hardware actuator driver for `SIMULATION_MODE=false`."""
    backend = config.driver_backend
    if backend == "serial":
        return Esp32SerialDriver(config)
    if backend == "gpio":
        return RaspberryPiGpioDriver(config)
    if backend == "auto":
        try:
            return Esp32SerialDriver(config)
        except Exception as serial_exc:
            LOGGER.info("ESP32 serial not available (%s); attempting Raspberry Pi GPIO", serial_exc)
            return RaspberryPiGpioDriver(config)
    raise ValueError(f"Unsupported DRIVER_BACKEND: {config.driver_backend}")
