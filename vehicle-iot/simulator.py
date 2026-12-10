#!/usr/bin/env python3
"""Live garbage-van telemetry simulator and demo control panel."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import threading
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROUTE = [
    (12.9716, 77.5946), (12.9723, 77.5980), (12.9738, 77.6017),
    (12.9756, 77.6052), (12.9775, 77.6094), (12.9801, 77.6120),
    (12.9830, 77.6143), (12.9857, 77.6178), (12.9882, 77.6211),
]
TRUCK_ID = "VAN-01"
TRIP_ID = "TRIP-101"
INTERVAL_SECONDS = 2


class Controls:
    def __init__(self) -> None:
        self.mode = "normal"
        self.weight_offset = 0.0
        self.stop = False
        self.lock = threading.Lock()

    def select(self, mode: str) -> None:
        with self.lock:
            self.mode = mode
            self.weight_offset = -5.0 if mode == "weight_drop" else 0.0

    def snapshot(self) -> tuple[str, float]:
        with self.lock:
            return self.mode, self.weight_offset


def keyboard_reader(controls: Controls) -> None:
    """Read single-key commands without blocking telemetry on Windows or POSIX."""
    try:
        if os.name == "nt":
            import msvcrt
            while not controls.stop:
                if msvcrt.kbhit():
                    key = msvcrt.getwch()
                    handle_key(key, controls)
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
                        handle_key(sys.stdin.read(1), controls)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except (ImportError, OSError, termios.error if os.name != "nt" else OSError):
        return


def handle_key(key: str, controls: Controls) -> None:
    actions = {"1": ("normal", "Normal transit"),
               "2": ("fall", "Bag fall simulated"),
               "3": ("weight_drop", "Weight drop (-5 kg) simulated"),
               "4": ("illegal_stop", "Illegal dumping stop simulated"),
               "q": ("quit", "Stopping simulator")}
    if key not in actions:
        return
    mode, label = actions[key]
    print(f"\n[{key}] {label}")
    if mode == "quit":
        controls.stop = True
    else:
        controls.select(mode)


def route_point(index: int, illegal_stop: bool) -> tuple[float, float, float, float]:
    """Return latitude, longitude, speed, heading along an interpolated route."""
    if illegal_stop:
        # A plausible side street a few hundred metres away from the route.
        return 12.9788, 77.6031, 0.0, 0.0
    segment = (index // 10) % (len(ROUTE) - 1)
    fraction = (index % 10) / 10
    a, b = ROUTE[segment], ROUTE[segment + 1]
    lat = a[0] + (b[0] - a[0]) * fraction
    lng = a[1] + (b[1] - a[1]) * fraction
    heading = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360
    return lat, lng, round(random.uniform(24.0, 32.0), 1), round(heading, 1)


def post_json(url: str, payload: dict, timeout: float) -> tuple[int, str]:
    request = Request(url, data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read().decode("utf-8", "replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    default_backend = os.getenv("BACKEND_URL", "http://localhost:8000")
    parser.add_argument("--backend", default=default_backend,
                        help="Backend base URL (default: BACKEND_URL env or http://localhost:8000)")
    parser.add_argument("--truck-id", default=TRUCK_ID)
    parser.add_argument("--trip-id", default=TRIP_ID)
    parser.add_argument("--pre-load-kg", type=float, default=150.0)
    parser.add_argument("--interval", type=float, default=INTERVAL_SECONDS)
    parser.add_argument("--timeout", type=float, default=2.0)
    parser.add_argument("--once", action="store_true", help="Send one telemetry sample and exit")
    parser.add_argument("--unauthorized-off-route-stop", action="store_true",
                        help="Begin at an unauthorized off-route stop")
    parser.add_argument("--fall", action="store_true", help="Begin with a rear exit fall event")
    parser.add_argument("--weight-drop-kg", type=float, default=0.0,
                        help="Begin with a simulated weight drop")
    args = parser.parse_args()
    if args.pre_load_kg <= 0 or args.interval <= 0 or args.timeout <= 0:
        parser.error("weights, interval, and timeout must be positive")

    backend = args.backend.rstrip("/")
    controls = Controls()
    if args.unauthorized_off_route_stop:
        controls.select("illegal_stop")
    elif args.fall:
        controls.select("fall")
    elif args.weight_drop_kg:
        controls.select("weight_drop")
        controls.weight_offset = -abs(args.weight_drop_kg)

    # Start a trip once so the backend records the dock measurement.
    start_payload = {"truck_id": args.truck_id, "trip_id": args.trip_id,
                     "pre_load_kg": args.pre_load_kg,
                     "timestamp": datetime.now(timezone.utc).isoformat()}
    try:
        status, body = post_json(f"{backend}/api/trips/start", start_payload, args.timeout)
        print(f"Trip start: HTTP {status} {body[:240]}")
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        print(f"Trip start unavailable ({exc}); continuing telemetry", file=sys.stderr)

    print("Controls: [1] Normal Transit  [2] Bag Fall  [3] Weight Drop (-5 kg) "
          "[4] Illegal Dumping Stop  [q] Quit")
    if not args.once:
        threading.Thread(target=keyboard_reader, args=(controls,), daemon=True).start()

    tick = 0
    try:
        while not controls.stop:
            mode, offset = controls.snapshot()
            if args.weight_drop_kg and tick == 0:
                offset = -abs(args.weight_drop_kg)
            illegal = mode == "illegal_stop"
            lat, lng, speed, heading = route_point(tick, illegal)
            fall = mode == "fall" and speed > 2
            load = max(0.0, args.pre_load_kg + offset)
            alert = None
            if fall:
                alert = "WASTE_FALL_DETECTED"
            elif abs(load - args.pre_load_kg) / args.pre_load_kg > 0.03:
                alert = "WEIGHT_VARIANCE_ALERT"
            elif illegal:
                alert = "UNAUTHORIZED_DUMPING_STOP"
            payload = {
                "truck_id": args.truck_id, "trip_id": args.trip_id,
                "lat": lat, "lng": lng, "speed_kmh": speed, "heading": heading,
                "pre_load_kg": args.pre_load_kg, "current_load_kg": round(load, 1),
                "tailgate_open": fall, "exit_fall_detected": fall,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if alert:
                payload["alert_type"] = alert
            try:
                status, body = post_json(f"{backend}/api/telemetry", payload, args.timeout)
                print(f"{payload['timestamp']} {lat:.5f},{lng:.5f} "
                      f"speed={speed:.1f} load={load:.1f}kg "
                      f"alert={alert or '-'} HTTP {status} {body[:120]}")
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                print(f"Telemetry POST failed: {exc}", file=sys.stderr)
            if args.once:
                break
            tick += 1
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nSimulator stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
