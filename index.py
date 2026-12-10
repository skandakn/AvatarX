"""Vercel Python WSGI entrypoint for the public AvatarX `app` service."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Callable, Iterable, List, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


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


def _fetch_internal_vehicle_iot(endpoint: str) -> dict | None:
    """Call internal `vehicle-iot` service using Vercel's injected VEHICLE_IOT_URL binding."""
    base_url = os.environ.get("VEHICLE_IOT_URL", "").strip()
    if not base_url:
        return None
    target_url = urljoin(base_url.rstrip("/") + "/", endpoint.lstrip("/"))
    req = Request(target_url, headers={"Accept": "application/json"}, method="GET")
    with urlopen(req, timeout=3.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def app(environ: dict, start_response: Callable) -> Iterable[bytes]:
    """Standard WSGI entrypoint routing public traffic and calling internal `vehicle-iot`."""
    path = environ.get("PATH_INFO", "/") or "/"

    if path in {"/", "/health"}:
        vehicle_iot_status = None
        vehicle_iot_error = None
        if os.environ.get("VEHICLE_IOT_URL"):
            try:
                vehicle_iot_status = _fetch_internal_vehicle_iot("health")
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                vehicle_iot_error = str(exc)

        return _json_response(
            start_response,
            "200 OK",
            {
                "status": "ok",
                "service": "app",
                "branch": "feat/vehicle-iot",
                "vehicle_iot_binding_configured": bool(os.environ.get("VEHICLE_IOT_URL")),
                "vehicle_iot_health": vehicle_iot_status,
                "vehicle_iot_error": vehicle_iot_error,
                "note": "Run vehicle-iot/simulator.py locally for interactive GPS, exit-fall, and weight simulation.",
                "endpoints": ["/", "/health", "/api/telemetry/sample"],
            },
        )

    if path == "/api/telemetry/sample":
        if os.environ.get("VEHICLE_IOT_URL"):
            try:
                sample = _fetch_internal_vehicle_iot("api/telemetry/sample")
                if sample is not None:
                    sample["proxied_via"] = "app->vehicle-iot"
                    return _json_response(start_response, "200 OK", sample)
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                return _json_response(
                    start_response,
                    "502 Bad Gateway",
                    {"error": "Failed to reach internal vehicle-iot service", "detail": str(exc)},
                )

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
                "proxied_via": "local-fallback",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    return _json_response(
        start_response,
        "404 Not Found",
        {"error": "Not found", "path": path},
    )
