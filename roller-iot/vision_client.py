"""Vision API client and offline mock waste classifier for AvatarX roller scanner."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import requests

from config import DEFAULT_BIN_ANGLES, RollerConfig

LOGGER = logging.getLogger("roller_iot.vision")

# Aligned with ai-vision/mapper.py 5-bin biomedical & municipal waste taxonomy:
#   YELLOW (35)  : Infectious / blood-contaminated & hazardous items
#   RED    (80)  : Contaminated recyclable plastics & tubing
#   WHITE  (125) : Sharps (syringes, needles, blades)
#   BLUE   (160) : Glassware, vials & ampoules
#   GREEN  (10)  : General, paper/cardboard & biodegradable waste
KEYWORD_CLASS_MAP: Dict[str, Tuple[str, str]] = {
    "blooded": ("blooded_cotton", "YELLOW"),
    "cotton": ("blooded_cotton", "YELLOW"),
    "gauze": ("gauze", "YELLOW"),
    "bandage": ("bandage", "YELLOW"),
    "mask": ("surgical_mask", "YELLOW"),
    "swab": ("swab", "YELLOW"),
    "battery": ("battery_pack", "YELLOW"),
    "hazard": ("hazardous_medical", "YELLOW"),
    "plastic": ("plastic_bottle", "RED"),
    "bottle": ("plastic_bottle", "RED"),
    "iv_tube": ("iv_tube", "RED"),
    "tubing": ("iv_tube", "RED"),
    "glove": ("latex_gloves", "RED"),
    "wrapper": ("plastic_bag", "RED"),
    "syringe": ("syringe", "WHITE"),
    "needle": ("needle", "WHITE"),
    "sharp": ("sharps", "WHITE"),
    "scalpel": ("scalpel", "WHITE"),
    "blade": ("surgical_blade", "WHITE"),
    "vial": ("glass_vial", "BLUE"),
    "ampoule": ("ampoule", "BLUE"),
    "glass": ("glass_bottle", "BLUE"),
    "jar": ("glass_bottle", "BLUE"),
    "apple": ("apple_core", "GREEN"),
    "banana": ("banana_peel", "GREEN"),
    "food": ("food_waste", "GREEN"),
    "organic": ("organic_waste", "GREEN"),
    "cardboard": ("cardboard_box", "GREEN"),
    "box": ("cardboard_box", "GREEN"),
    "paper": ("scrap_paper", "GREEN"),
    "can": ("aluminum_can", "GREEN"),
    "aluminum": ("aluminum_can", "GREEN"),
}

FALLBACK_CLASSES: Tuple[Tuple[str, str], ...] = (
    ("surgical_mask", "YELLOW"),
    ("plastic_bottle", "RED"),
    ("syringe", "WHITE"),
    ("glass_vial", "BLUE"),
    ("organic_waste", "GREEN"),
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
    return "GREEN"


def _extract_primary_item(items: Any, target_bin: Optional[str]) -> Optional[Mapping[str, Any]]:
    if not isinstance(items, list) or not items:
        return None
    dict_items: List[Mapping[str, Any]] = [it for it in items if isinstance(it, Mapping)]
    if not dict_items:
        return None
    if target_bin:
        matching = [
            it for it in dict_items
            if str(it.get("bin_color", "")).strip().upper() == target_bin
        ]
        if matching:
            return max(matching, key=lambda it: float(it.get("confidence", 0.0) or 0.0))
    return max(dict_items, key=lambda it: float(it.get("confidence", 0.0) or 0.0))


def _normalize_api_response(
    payload: Mapping[str, Any],
    bin_angles: Mapping[str, int],
) -> ClassificationResult:
    raw_bin = payload.get("primary_bin") or payload.get("bin_color") or payload.get("bin")
    primary_bin = str(raw_bin).strip().upper() if raw_bin else None

    primary_item = _extract_primary_item(payload.get("items"), primary_bin)

    raw_label = (
        (primary_item.get("label") or primary_item.get("raw_class")) if primary_item else None
    ) or (
        payload.get("item_label")
        or payload.get("label")
        or payload.get("class_name")
        or payload.get("class")
        or payload.get("waste_type")
        or "unknown_waste"
    )
    item_label = str(raw_label).strip()

    raw_conf = (
        primary_item.get("confidence") if primary_item and primary_item.get("confidence") is not None
        else payload.get("confidence", payload.get("score", 0.85))
    )
    try:
        confidence = max(0.0, min(1.0, round(float(raw_conf), 4)))
    except (TypeError, ValueError):
        confidence = 0.85

    bin_color = primary_bin or (
        str(primary_item.get("bin_color", "")).strip().upper() if primary_item else ""
    ) or infer_bin_for_label(item_label)
    if bin_color not in bin_angles:
        bin_color = infer_bin_for_label(item_label)

    raw_angle = (
        payload.get("primary_servo_angle")
        if payload.get("primary_servo_angle") is not None
        else (
            primary_item.get("servo_angle")
            if primary_item and primary_item.get("servo_angle") is not None
            else payload.get("servo_angle", payload.get("angle"))
        )
    )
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
