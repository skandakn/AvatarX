"""Vision API client and offline mock waste classifier for AvatarX roller scanner."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple

import requests

from config import DEFAULT_BIN_ANGLES, RollerConfig

LOGGER = logging.getLogger("roller_iot.vision")

# Keyword -> (normalized_label, bin_color)
KEYWORD_CLASS_MAP: Dict[str, Tuple[str, str]] = {
    "plastic": ("plastic_bottle", "YELLOW"),
    "bottle": ("plastic_bottle", "YELLOW"),
    "wrapper": ("snack_wrapper", "YELLOW"),
    "can": ("aluminum_can", "YELLOW"),
    "aluminum": ("aluminum_can", "YELLOW"),
    "metal": ("metal_can", "YELLOW"),
    "pharma": ("pharmaceutical_blister", "YELLOW"),
    "cardboard": ("cardboard_box", "BLUE"),
    "box": ("cardboard_box", "BLUE"),
    "paper": ("paper_sheet", "BLUE"),
    "newspaper": ("newspaper", "BLUE"),
    "glass": ("glass_jar", "BLUE"),
    "jar": ("glass_jar", "BLUE"),
    "cup": ("paper_cup", "BLUE"),
    "apple": ("apple_core", "GREEN"),
    "banana": ("banana_peel", "GREEN"),
    "food": ("food_scrap", "GREEN"),
    "organic": ("organic_waste", "GREEN"),
    "leaf": ("garden_waste", "GREEN"),
    "compost": ("organic_waste", "GREEN"),
    "tea": ("tea_bag", "GREEN"),
    "syringe": ("medical_syringe", "RED"),
    "sharp": ("medical_syringe", "RED"),
    "medical": ("medical_waste", "RED"),
    "chemo": ("trace_chemo", "RED"),
    "battery": ("battery_pack", "RED"),
    "ewaste": ("e_waste_device", "RED"),
    "cable": ("e_waste_cable", "RED"),
    "mask": ("soiled_mask", "RED"),
    "hazard": ("hazardous_waste", "RED"),
}

FALLBACK_CLASSES: Tuple[Tuple[str, str], ...] = (
    ("plastic_bottle", "YELLOW"),
    ("cardboard_box", "BLUE"),
    ("apple_core", "GREEN"),
    ("battery_pack", "RED"),
)


@dataclass(frozen=True)
class ClassificationResult:
    """Normalized classification returned by Member 1's Vision API or offline mock."""

    item_label: str
    confidence: float
    bin_color: str
    servo_angle: int
    source: str  # "vision_api" | "mock_offline"


def infer_bin_for_label(label: str) -> str:
    """Resolve a waste item label to its target bin color."""
    normalized = label.strip().lower().replace("-", "_").replace(" ", "_")
    for keyword, (_, bin_color) in KEYWORD_CLASS_MAP.items():
        if keyword in normalized:
            return bin_color
    return "YELLOW"


def _normalize_api_response(
    payload: Mapping[str, object],
    bin_angles: Mapping[str, int],
) -> ClassificationResult:
    raw_label = (
        payload.get("item_label")
        or payload.get("label")
        or payload.get("class_name")
        or payload.get("class")
        or payload.get("waste_type")
        or "unknown_waste"
    )
    item_label = str(raw_label).strip()

    raw_conf = payload.get("confidence", payload.get("score", 0.9))
    try:
        confidence = max(0.0, min(1.0, round(float(raw_conf), 4)))
    except (TypeError, ValueError):
        confidence = 0.9

    raw_bin = payload.get("bin_color") or payload.get("bin")
    bin_color = str(raw_bin).strip().upper() if raw_bin else infer_bin_for_label(item_label)
    if bin_color not in bin_angles:
        bin_color = infer_bin_for_label(item_label)

    raw_angle = payload.get("servo_angle", payload.get("angle"))
    if raw_angle is not None:
        try:
            servo_angle = int(round(float(raw_angle)))
        except (TypeError, ValueError):
            servo_angle = int(bin_angles.get(bin_color, DEFAULT_BIN_ANGLES["YELLOW"]))
    else:
        servo_angle = int(bin_angles.get(bin_color, DEFAULT_BIN_ANGLES["YELLOW"]))

    return ClassificationResult(
        item_label=item_label,
        confidence=confidence,
        bin_color=bin_color,
        servo_angle=servo_angle,
        source="vision_api",
    )


def mock_classify(
    image_bytes: bytes,
    source_name: Optional[str],
    bin_angles: Mapping[str, int],
) -> ClassificationResult:
    """Deterministic offline classifier for simulator demos when Member 1 is offline."""
    stem = Path(source_name).stem.lower() if source_name else ""
    matched: Optional[Tuple[str, str]] = None
    for keyword, mapping in KEYWORD_CLASS_MAP.items():
        if keyword in stem:
            matched = mapping
            break

    digest = hashlib.sha256(image_bytes or stem.encode("utf-8")).digest()
    if matched is None:
        matched = FALLBACK_CLASSES[digest[0] % len(FALLBACK_CLASSES)]

    item_label, bin_color = matched
    confidence = round(0.86 + (digest[1] / 255.0) * 0.12, 2)
    servo_angle = int(bin_angles.get(bin_color, DEFAULT_BIN_ANGLES.get(bin_color, 90)))

    return ClassificationResult(
        item_label=item_label,
        confidence=confidence,
        bin_color=bin_color,
        servo_angle=servo_angle,
        source="mock_offline",
    )


class VisionClient:
    """HTTP client for Member 1's vision API with optional simulator offline fallback."""

    def __init__(
        self,
        config: RollerConfig,
        session: Optional[requests.Session] = None,
        offline_cooldown_seconds: float = 10.0,
    ) -> None:
        self._config = config
        self._session = session or requests.Session()
        self._offline_cooldown_seconds = offline_cooldown_seconds
        self._retry_after_monotonic: float = 0.0

    def classify_frame(
        self,
        image_bytes: bytes,
        filename: str = "frame.jpg",
        mime_type: str = "image/jpeg",
    ) -> ClassificationResult:
        """Send captured frame to Member 1's API, or mock locally if configured."""
        url = self._config.vision_api_url
        primary_field = self._config.vision_file_field

        if self._config.vision_mock_fallback and time.monotonic() < self._retry_after_monotonic:
            return mock_classify(image_bytes, filename, self._config.bin_angles)

        try:
            response = self._post_image(url, primary_field, filename, image_bytes, mime_type)
            if response.status_code == 422 and primary_field != "image" and "image" in response.text.lower():
                response = self._post_image(url, "image", filename, image_bytes, mime_type)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, Mapping):
                raise ValueError(f"Expected JSON object from vision API, got {type(data).__name__}")
            self._retry_after_monotonic = 0.0
            return _normalize_api_response(data, self._config.bin_angles)
        except (requests.RequestException, ValueError) as exc:
            if self._config.vision_mock_fallback:
                self._retry_after_monotonic = time.monotonic() + self._offline_cooldown_seconds
                LOGGER.warning(
                    "Vision API unavailable at %s (%s); using offline mock classifier (retrying in %.0fs)",
                    url,
                    type(exc).__name__,
                    self._offline_cooldown_seconds,
                )
                LOGGER.debug("Vision API error detail: %s", exc)
                return mock_classify(image_bytes, filename, self._config.bin_angles)
            raise RuntimeError(f"Vision classification failed: {exc}") from exc

    def _post_image(
        self,
        url: str,
        field_name: str,
        filename: str,
        image_bytes: bytes,
        mime_type: str,
    ) -> requests.Response:
        connect_timeout = min(0.6, self._config.vision_timeout_seconds)
        return self._session.post(
            url,
            files={field_name: (filename, image_bytes, mime_type)},
            data={"station_id": self._config.station_id},
            timeout=(connect_timeout, self._config.vision_timeout_seconds),
        )

    def close(self) -> None:
        self._session.close()
