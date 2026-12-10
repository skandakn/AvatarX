"""Backend telemetry client for Member 5's scanner events API."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests

from config import RollerConfig

LOGGER = logging.getLogger("roller_iot.backend")


@dataclass(frozen=True)
class ScannerEvent:
    """Segregation event payload delivered to Member 5's Backend API."""

    station_id: str
    item_label: str
    confidence: float
    bin_color: str
    servo_angle: int
    bin_fill_pct: float
    timestamp: str

    @classmethod
    def build(
        cls,
        station_id: str,
        item_label: str,
        confidence: float,
        bin_color: str,
        servo_angle: int,
        bin_fill_pct: float,
        timestamp: Optional[str] = None,
    ) -> "ScannerEvent":
        return cls(
            station_id=station_id,
            item_label=item_label,
            confidence=round(float(confidence), 4),
            bin_color=bin_color.strip().upper(),
            servo_angle=int(servo_angle),
            bin_fill_pct=round(float(bin_fill_pct), 1),
            timestamp=timestamp or datetime.now(timezone.utc).isoformat(),
        )

    def to_payload(self) -> Dict[str, Any]:
        """Serialize strictly to the 7-field JSON contract for `/api/scanner/events`."""
        return {
            "station_id": self.station_id,
            "item_label": self.item_label,
            "confidence": self.confidence,
            "bin_color": self.bin_color,
            "servo_angle": self.servo_angle,
            "bin_fill_pct": self.bin_fill_pct,
            "timestamp": self.timestamp,
        }


@dataclass(frozen=True)
class DeliveryResult:
    """Outcome of posting an event to Member 5's Backend API."""

    ok: bool
    status_code: Optional[int] = None
    response_body: str = ""
    error: Optional[str] = None


class BackendClient:
    """Posts real-time scanner segregation events to Member 5's FastAPI/Flask backend."""

    def __init__(self, config: RollerConfig, session: Optional[requests.Session] = None) -> None:
        self._config = config
        self._session = session or requests.Session()

    def send_event(self, event: ScannerEvent) -> DeliveryResult:
        """POST a segregation event JSON payload without raising on transient network errors."""
        payload = event.to_payload()
        connect_timeout = min(0.6, self._config.backend_timeout_seconds)
        try:
            response = self._session.post(
                self._config.backend_events_url,
                json=payload,
                timeout=(connect_timeout, self._config.backend_timeout_seconds),
            )
            ok = 200 <= response.status_code < 300
            if not ok:
                LOGGER.warning(
                    "Backend returned HTTP %s: %s",
                    response.status_code,
                    response.text[:200],
                )
            return DeliveryResult(
                ok=ok,
                status_code=response.status_code,
                response_body=response.text[:240],
                error=None if ok else f"HTTP {response.status_code}",
            )
        except requests.RequestException as exc:
            short_err = type(exc).__name__
            LOGGER.warning("Backend offline at %s (%s)", self._config.backend_events_url, short_err)
            LOGGER.debug("Backend POST error detail: %s", exc)
            return DeliveryResult(ok=False, error=short_err)

    def close(self) -> None:
        self._session.close()
