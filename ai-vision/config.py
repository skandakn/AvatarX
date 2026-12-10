"""Runtime configuration for the AvatarX ai-vision microservice."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Environment-backed configuration settings."""

    host: str = "0.0.0.0"
    port: int = 8001
    vision_model_path: str = "yolov8n.pt"
    # "auto": try Ultralytics YOLO first, fall back to heuristic CV if unavailable/empty
    # "yolo": strictly use Ultralytics YOLO
    # "fallback": force lightweight CPU demo_fallback engine (zero model download)
    vision_engine_mode: str = "auto"
    conf_threshold: float = 0.25
    iou_threshold: float = 0.45
    enable_cors: bool = True

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
