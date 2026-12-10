#!/usr/bin/env python3
"""Automated roller-conveyor waste scanner controller (Hardware & Simulator modes)."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Dict, Optional

from backend_client import BackendClient, DeliveryResult, ScannerEvent
from config import RollerConfig
from hardware import (
    BaseActuatorDriver,
    BaseCameraSource,
    CapturedFrame,
    FolderSimulatorCameraSource,
    OpenCVCameraSource,
    SimulatorDriver,
    build_hardware_driver,
)
from vision_client import ClassificationResult, VisionClient

LOGGER = logging.getLogger("roller_iot")


class BeltState(str, Enum):
    """Explicit conveyor belt finite-state machine states."""

    IDLE = "IDLE"
    SCANNING = "SCANNING"

    @staticmethod
    def pushing(bin_color: str) -> str:
        return f"PUSHING_TO_{bin_color.strip().upper()}"


class DemoControls:
    """Thread-safe interactive keyboard controls for live Simulator Mode demos."""

    def __init__(self) -> None:
        self.paused = False
        self.trigger_requested = False
        self.empty_requested = False
        self.stop = False
        self._lock = threading.Lock()

    def handle_key(self, key: str) -> None:
        ch = key.lower()
        with self._lock:
            if ch == "p":
                self.paused = not self.paused
                state = "PAUSED" if self.paused else "RESUMED"
                print(f"\n[p] Conveyor {state}")
            elif ch == "t":
                self.trigger_requested = True
                print("\n[t] Manual item scan queued")
            elif ch == "e":
                self.empty_requested = True
                print("\n[e] Bin empty reset queued")
            elif ch == "q":
                self.stop = True
                print("\n[q] Stopping roller controller")

    def consume_flags(self) -> tuple[bool, bool, bool, bool]:
        with self._lock:
            trig = self.trigger_requested
            empty = self.empty_requested
            self.trigger_requested = False
            self.empty_requested = False
            return self.stop, self.paused, trig, empty


def start_keyboard_listener(controls: DemoControls) -> None:
    """Non-blocking single-key reader supporting Windows and POSIX terminals."""
    if not sys.stdin or not sys.stdin.isatty():
        return

    def _reader() -> None:
        try:
            if os.name == "nt":
                import msvcrt

                while not controls.stop:
                    if msvcrt.kbhit():
                        controls.handle_key(msvcrt.getwch())
                    time.sleep(0.05)
            else:
                import select
                import termios
                import tty

                fd = sys.stdin.fileno()
                old = termios.tcgetattr(fd)
                try:
                    tty.setcbreak(fd)
                    while not controls.stop:
                        ready, _, _ = select.select([sys.stdin], [], [], 0.1)
                        if ready:
                            controls.handle_key(sys.stdin.read(1))
                finally:
                    termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except Exception:
            return

    threading.Thread(target=_reader, daemon=True).start()


@dataclass(frozen=True)
class CycleReport:
    """Result of one complete roller scan-classify-divert-report cycle."""

    classification: ClassificationResult
    event: ScannerEvent
    delivery: DeliveryResult
    states_visited: tuple[str, ...]
    frame_origin: str
    filename: str


class RollerController:
    """Coordinates conveyor state transitions, vision inference, actuation, and backend telemetry."""

    def __init__(
        self,
        config: RollerConfig,
        camera: BaseCameraSource,
        driver: BaseActuatorDriver,
        vision: VisionClient,
        backend: BackendClient,
        on_state_change: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self._config = config
        self._camera = camera
        self._driver = driver
        self._vision = vision
        self._backend = backend
        self._on_state_change = on_state_change
        self.state: str = BeltState.IDLE.value

    def _transition(self, next_state: str) -> str:
        prev = self.state
        self.state = next_state
        LOGGER.info("STATE: %s -> %s", prev, next_state)
        if self._on_state_change:
            self._on_state_change(prev, next_state)
        return next_state

    def run_cycle(self) -> Optional[CycleReport]:
        """Execute a single detection -> scan -> divert -> telemetry cycle."""
        if not self._driver.wait_for_trigger(timeout_seconds=0.5):
            return None

        visited = [self.state]
        visited.append(self._transition(BeltState.SCANNING.value))

        frame: Optional[CapturedFrame] = self._camera.capture()
        if frame is None:
            LOGGER.warning("No frame captured; returning belt to IDLE")
            visited.append(self._transition(BeltState.IDLE.value))
            return None

        classification = self._vision.classify_frame(
            image_bytes=frame.image_bytes,
            filename=frame.filename,
            mime_type=frame.mime_type,
        )

        push_state = BeltState.pushing(classification.bin_color)
        visited.append(self._transition(push_state))

        bin_fill_pct = self._driver.divert(
            bin_color=classification.bin_color,
            servo_angle=classification.servo_angle,
        )

        event = ScannerEvent.build(
            station_id=self._config.station_id,
            item_label=classification.item_label,
            confidence=classification.confidence,
            bin_color=classification.bin_color,
            servo_angle=classification.servo_angle,
            bin_fill_pct=bin_fill_pct,
        )
        delivery = self._backend.send_event(event)

        if bin_fill_pct >= self._config.bin_alert_threshold_pct:
            LOGGER.warning(
                "BIN ALERT: %s bin at %.1f%% (threshold %.1f%%)",
                event.bin_color,
                bin_fill_pct,
                self._config.bin_alert_threshold_pct,
            )

        visited.append(self._transition(BeltState.IDLE.value))

        return CycleReport(
            classification=classification,
            event=event,
            delivery=delivery,
            states_visited=tuple(visited),
            frame_origin=frame.origin,
            filename=frame.filename,
        )

    def close(self) -> None:
        for component in (self._camera, self._driver, self._vision, self._backend):
            try:
                component.close()
            except Exception as exc:
                LOGGER.debug("Cleanup error for %s: %s", type(component).__name__, exc)


def build_controller(config: RollerConfig) -> RollerController:
    """Construct the controller wired to either Simulator or Hardware backends."""
    if config.simulation_mode:
        camera: BaseCameraSource = FolderSimulatorCameraSource(
            watch_dir=config.sim_watch_dir,
            samples_dir=config.sim_samples_dir,
            cycle_samples=config.sim_cycle_samples,
        )
        driver: BaseActuatorDriver = SimulatorDriver(config)
    else:
        camera = OpenCVCameraSource(
            camera_index=config.camera_index,
            warmup_frames=config.camera_warmup_frames,
        )
        driver = build_hardware_driver(config)

    vision = VisionClient(config)
    backend = BackendClient(config)
    return RollerController(
        config=config,
        camera=camera,
        driver=driver,
        vision=vision,
        backend=backend,
    )


def _format_fills(fills: Dict[str, float]) -> str:
    return " ".join(f"{k}={v:.1f}%" for k, v in fills.items())


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=None, help="Path to .env file")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--sim", action="store_true", help="Force SIMULATION_MODE=true")
    mode_group.add_argument("--hw", action="store_true", help="Force SIMULATION_MODE=false")
    parser.add_argument("--once", action="store_true", help="Run a single cycle and exit")
    parser.add_argument("--max-cycles", type=int, default=None, help="Stop after N completed scans")
    parser.add_argument("--interval", type=float, default=None, help="Seconds between simulated items")
    parser.add_argument("--watch-dir", type=Path, default=None, help="Override SIM_WATCH_DIR")
    parser.add_argument("--samples-dir", type=Path, default=None, help="Override SIM_SAMPLES_DIR")
    parser.add_argument("--vision-url", default=None, help="Override VISION_API_URL")
    parser.add_argument("--backend-url", default=None, help="Override BACKEND_EVENTS_URL")
    parser.add_argument("--no-keyboard", action="store_true", help="Disable interactive keyboard listener")
    parser.add_argument("--verbose", action="store_true", help="Enable DEBUG logging")
    return parser.parse_args(argv)


def _apply_cli_overrides(config: RollerConfig, args: argparse.Namespace) -> RollerConfig:
    updates: Dict[str, object] = {}
    if args.sim:
        updates["simulation_mode"] = True
        updates["vision_mock_fallback"] = True
    elif args.hw:
        updates["simulation_mode"] = False
    if args.interval is not None:
        updates["sim_interval_seconds"] = max(0.05, args.interval)
    if args.watch_dir is not None:
        updates["sim_watch_dir"] = args.watch_dir.resolve()
    if args.samples_dir is not None:
        updates["sim_samples_dir"] = args.samples_dir.resolve()
    if args.vision_url:
        updates["vision_api_url"] = args.vision_url.rstrip("/")
    if args.backend_url:
        updates["backend_events_url"] = args.backend_url.rstrip("/")
    if not updates:
        return config
    merged = {**config.__dict__, **updates}
    return RollerConfig(**merged)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    base_config = RollerConfig.from_env(env_file=args.env_file)
    config = _apply_cli_overrides(base_config, args)

    mode_label = "SIMULATOR" if config.simulation_mode else f"HARDWARE ({config.driver_backend})"
    print(f"=== AvatarX Roller Scanner [{config.station_id}] | Mode: {mode_label} ===")
    print(f"Vision API : {config.vision_api_url} (mock_fallback={config.vision_mock_fallback})")
    print(f"Backend API: {config.backend_events_url}")
    if config.simulation_mode:
        print(f"Watch Dir  : {config.sim_watch_dir}")
        print(f"Samples Dir: {config.sim_samples_dir}")
        if not args.once and not args.no_keyboard:
            print("Controls   : [t] Trigger scan  [e] Empty bins  [p] Pause/Resume  [q] Quit")

    controller = build_controller(config)
    controls = DemoControls()
    if config.simulation_mode and not args.once and not args.no_keyboard:
        start_keyboard_listener(controls)

    completed = 0
    try:
        while True:
            stop, paused, manual_trig, empty_req = controls.consume_flags()
            if stop:
                break
            if empty_req and isinstance(controller._driver, SimulatorDriver):
                controller._driver.empty_bins()
                print("Bins emptied: " + _format_fills(controller._driver.all_bin_fills()))
            if paused and not manual_trig:
                time.sleep(0.1)
                continue

            report = controller.run_cycle()
            if report is not None:
                completed += 1
                ev = report.event
                backend_status = (
                    f"HTTP {report.delivery.status_code}"
                    if report.delivery.ok
                    else f"OFFLINE ({report.delivery.error})"
                )
                print(
                    f"[{ev.timestamp}] {ev.station_id} | "
                    f"{' -> '.join(report.states_visited)} | "
                    f"src={report.frame_origin}:{report.filename} | "
                    f"item={ev.item_label} ({ev.confidence:.2f}, {report.classification.source}) -> "
                    f"bin={ev.bin_color} ({ev.servo_angle}deg, fill={ev.bin_fill_pct:.1f}%) | "
                    f"backend={backend_status}"
                )
                LOGGER.debug("Bin levels: %s", _format_fills(controller._driver.all_bin_fills()))

                if args.once or (args.max_cycles is not None and completed >= args.max_cycles):
                    break

                if config.simulation_mode:
                    deadline = time.monotonic() + config.sim_interval_seconds
                    while time.monotonic() < deadline:
                        stop, _, trig, empty_req = controls.consume_flags()
                        if stop:
                            break
                        if empty_req and isinstance(controller._driver, SimulatorDriver):
                            controller._driver.empty_bins()
                        if trig:
                            break
                        time.sleep(0.1)
                    if stop:
                        break
            else:
                if args.once:
                    break
                time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nRoller controller stopped by user")
    finally:
        controller.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
