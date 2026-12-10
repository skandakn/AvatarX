"""Runtime configuration for the AvatarX geo-dumpsite microservice."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Environment-backed settings for spatial scoring and geofencing."""

    host: str = "0.0.0.0"
    port: int = 8002
    default_lat: float = 12.9716
    default_lng: float = 77.5946
    default_radius_km: float = 15.0
    water_buffer_km: float = 1.0
    max_stop_seconds: int = 60
    enable_cors: bool = True
    osm_timeout_sec: int = 8

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
