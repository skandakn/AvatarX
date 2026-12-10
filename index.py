"""Vercel Python WSGI entrypoint for the AvatarX vehicle-iot branch."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Callable, Iterable, List, Tuple


def _json_response(
    start_response: Callable,
    status: str,
    payload: dict,
) -> List[bytes]:
    body = json.dumps(payload, indent=2).encode("utf-8")
    headers: List[Tuple[str, str]] = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Access-Control-Allow-Origin", "*"),
    ]
    start_response(status, headers)
    return [body]


def app(environ: dict, start_response: Callable) -> Iterable[bytes]:
    """Standard WSGI entrypoint recognized by Vercel's Python runtime."""
    path = environ.get("PATH_INFO", "/") or "/"

    if path in {"/", "/health"}:
        return _json_response(
            start_response,
            "200 OK",
            {
                "status": "ok",
                "service": "vehicle-iot",
                "branch": "feat/vehicle-iot",
                "note": "Run vehicle-iot/simulator.py locally for interactive GPS, exit-fall, and weight simulation.",
                "endpoints": ["/", "/health", "/api/telemetry/sample"],
            },
        )

    if path == "/api/telemetry/sample":
        return _json_response(
            start_response,
            "200 OK",
            {
                "truck_id": "VAN-01",
                "trip_id": "TRIP-101",
                "lat": 12.9716,
                "lng": 77.5946,
                "speed_kmh": 28.4,
                "pre_load_kg": 150.0,
                "current_load_kg": 150.0,
                "tailgate_open": False,
                "exit_fall_detected": False,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    return _json_response(
        start_response,
        "404 Not Found",
        {"error": "Not found", "path": path},
    )
