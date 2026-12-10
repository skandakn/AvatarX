"""Runtime configuration for the AvatarX backend-api orchestrator."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    """Backend service settings loaded from environment variables."""

    app_name: str = "AvatarX Backend Orchestrator"
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = f"sqlite:///{(BASE_DIR / 'avatarx.db').as_posix()}"

    vision_service_url: str = "http://localhost:8001"
    geo_service_url: str = "http://localhost:8002"
    service_timeout_seconds: float = 2.5
    geo_sites_cache_ttl_seconds: float = 60.0

    bin_alert_threshold_pct: float = 85.0
    weight_variance_threshold: float = 0.03  # 3% variance trigger

    @classmethod
    def from_env(cls) -> "Settings":
        default_db = (
            "sqlite:////tmp/avatarx.db"
            if os.getenv("VERCEL")
            else f"sqlite:///{(BASE_DIR / 'avatarx.db').as_posix()}"
        )
        return cls(
            host=os.getenv("BACKEND_HOST", "0.0.0.0"),
            port=int(os.getenv("BACKEND_PORT", "8000")),
            database_url=os.getenv("DATABASE_URL", default_db),
            vision_service_url=os.getenv("VISION_SERVICE_URL", "http://localhost:8001").rstrip("/"),
            geo_service_url=os.getenv("GEO_SERVICE_URL", "http://localhost:8002").rstrip("/"),
            service_timeout_seconds=float(os.getenv("SERVICE_TIMEOUT_SECONDS", "2.5")),
            geo_sites_cache_ttl_seconds=float(os.getenv("GEO_SITES_CACHE_TTL_SECONDS", "60.0")),
            bin_alert_threshold_pct=float(os.getenv("BIN_ALERT_THRESHOLD_PCT", "85.0")),
            weight_variance_threshold=float(os.getenv("WEIGHT_VARIANCE_THRESHOLD", "0.03")),
        )
