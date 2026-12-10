"""HTTP service clients for Member 1 (AI Vision) and Member 4 (Geo Service) with resilient fallbacks."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from config import Settings

LOGGER = logging.getLogger("backend_api.clients")

FALLBACK_DISPOSAL_GUIDES: Dict[str, Tuple[str, int, str]] = {
    "YELLOW": (
        "Infectious & Blood-Contaminated Waste",
        35,
        "Deposit in YELLOW non-chlorinated biohazard bag for incineration or autoclave treatment.",
    ),
    "RED": (
        "Contaminated Recyclable Plastics & Tubing",
        80,
        "Place in RED autoclaveable biohazard bin for thermal disinfection and plastic recycling.",
    ),
    "WHITE": (
        "Sharps (Needles, Syringes, Blades)",
        125,
        "Drop directly into puncture-proof WHITE sharps container. Never recap needles.",
    ),
    "BLUE": (
        "Medical Glassware, Vials & Ampoules",
        160,
        "Place in puncture-proof BLUE container for disinfection and glass recycling.",
    ),
    "GREEN": (
        "General & Biodegradable Non-Hazardous Waste",
        10,
        "Dispose in GREEN general/biodegradable municipal waste stream.",
    ),
}

FALLBACK_GEO_SITES: List[Dict[str, Any]] = [
    {
        "site_id": "SITE-01",
        "name": "Mavallipura Bio-Treatment & Landfill Zone",
        "lat": 13.1052,
        "lng": 77.5234,
        "radius_m": 450,
        "population_density_per_km2": 320,
        "suitability_score": 94.5,
        "capacity_pct": 41.0,
        "status": "RECOMMENDED",
    },
    {
        "site_id": "SITE-02",
        "name": "Doddaballapur Industrial Disposal Park",
        "lat": 13.2927,
        "lng": 77.5389,
        "radius_m": 500,
        "population_density_per_km2": 210,
        "suitability_score": 91.2,
        "capacity_pct": 28.5,
        "status": "RECOMMENDED",
    },
    {
        "site_id": "SITE-03",
        "name": "Mandur Buffer Transfer Facility",
        "lat": 13.0694,
        "lng": 77.7412,
        "radius_m": 400,
        "population_density_per_km2": 680,
        "suitability_score": 76.8,
        "capacity_pct": 64.0,
        "status": "SECONDARY",
    },
]


def _fallback_classify(filename: str) -> Dict[str, Any]:
    lower = filename.lower()
    if any(k in lower for k in ("syringe", "needle", "sharp", "scalpel", "blade")):
        label, bin_color = "syringe", "WHITE"
    elif any(k in lower for k in ("mask", "gauze", "blood", "cotton", "swab")):
        label, bin_color = "surgical_mask", "YELLOW"
    elif any(k in lower for k in ("vial", "glass", "ampoule")):
        label, bin_color = "glass_vial", "BLUE"
    elif any(k in lower for k in ("plastic", "bottle", "iv", "glove")):
        label, bin_color = "plastic_bottle", "RED"
    else:
        label, bin_color = "general_waste", "GREEN"

    category, angle, guide = FALLBACK_DISPOSAL_GUIDES[bin_color]
    return {
        "waste_class": label,
        "confidence": 0.91,
        "bin_color": bin_color,
        "servo_angle": angle,
        "disposal_guide": guide,
        "detections": [
            {
                "label": label,
                "confidence": 0.91,
                "bin_color": bin_color,
                "servo_angle": angle,
                "bbox": [64, 48, 256, 200],
            }
        ],
        "category": category,
        "vision_source": "fallback",
    }


def _normalize_vision_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    items = raw.get("items") or []
    primary_bin = str(raw.get("primary_bin") or raw.get("bin_color") or "YELLOW").upper()
    primary_item = items[0] if items and isinstance(items[0], dict) else {}

    waste_class = str(
        primary_item.get("label")
        or raw.get("waste_class")
        or raw.get("label")
        or "medical_waste"
    )
    confidence = float(
        primary_item.get("confidence")
        if primary_item.get("confidence") is not None
        else raw.get("confidence", 0.9)
    )
    _, default_angle, default_guide = FALLBACK_DISPOSAL_GUIDES.get(
        primary_bin,
        FALLBACK_DISPOSAL_GUIDES["YELLOW"],
    )
    servo_angle = int(
        raw.get("primary_servo_angle")
        if raw.get("primary_servo_angle") is not None
        else primary_item.get("servo_angle", default_angle)
    )
    disposal_guide = str(
        raw.get("primary_disposal_instruction")
        or primary_item.get("disposal_instruction")
        or raw.get("disposal_guide")
        or default_guide
    )
    return {
        "waste_class": waste_class,
        "confidence": round(confidence, 4),
        "bin_color": primary_bin,
        "servo_angle": servo_angle,
        "disposal_guide": disposal_guide,
        "detections": items
        or [
            {
                "label": waste_class,
                "confidence": round(confidence, 4),
                "bin_color": primary_bin,
                "servo_angle": servo_angle,
                "bbox": [40, 40, 220, 220],
            }
        ],
        "annotated_image_base64": raw.get("annotated_image_base64"),
        "vision_source": "live",
    }


class ServiceClients:
    """Async clients for Vision (:8001) and Geo (:8002) with TTL site caching."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._sites_cache: Optional[Dict[str, Any]] = None
        self._sites_cache_expires: float = 0.0

    async def classify_waste_image(
        self,
        image_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> Dict[str, Any]:
        url = f"{self._settings.vision_service_url}/api/vision/classify"
        try:
            async with httpx.AsyncClient(timeout=self._settings.service_timeout_seconds) as client:
                resp = await client.post(
                    url,
                    files={"file": (filename, image_bytes, content_type or "image/jpeg")},
                )
                resp.raise_for_status()
                return _normalize_vision_payload(resp.json())
        except Exception as exc:
            LOGGER.warning("Vision service unavailable at %s (%s); using fallback", url, type(exc).__name__)
            return _fallback_classify(filename)

    async def check_geo_location(
        self,
        lat: float,
        lng: float,
        dumpsite_id: Optional[str] = None,
        speed_kmh: float = 0.0,
    ) -> Dict[str, Any]:
        url = f"{self._settings.geo_service_url}/api/geo/check-location"
        try:
            async with httpx.AsyncClient(timeout=self._settings.service_timeout_seconds) as client:
                resp = await client.post(
                    url,
                    json={
                        "lat": lat,
                        "lng": lng,
                        "dumpsite_id": dumpsite_id,
                        "speed_kmh": speed_kmh,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return {
                    "authorized": bool(data.get("authorized", data.get("in_authorized_zone", False))),
                    "unauthorized_stop": bool(data.get("unauthorized_stop", False)),
                    "zone_name": str(data.get("zone_name", data.get("status", "CHECKED"))),
                    "distance_to_site_m": data.get("distance_to_site_m"),
                    "geo_source": "live",
                }
        except Exception as exc:
            LOGGER.debug("Geo check unavailable at %s (%s); applying local geofence check", url, type(exc).__name__)
            return self._local_geofence_fallback(lat=lat, lng=lng, speed_kmh=speed_kmh)

    def _local_geofence_fallback(self, lat: float, lng: float, speed_kmh: float) -> Dict[str, Any]:
        # Authorized if near any known fallback dumpsite (~0.005 deg ~ 550m);
        # flag unauthorized_stop if stopped (speed < 2 km/h) outside authorized zone.
        for site in FALLBACK_GEO_SITES:
            if abs(lat - site["lat"]) <= 0.005 and abs(lng - site["lng"]) <= 0.005:
                return {
                    "authorized": True,
                    "unauthorized_stop": False,
                    "zone_name": site["site_id"],
                    "distance_to_site_m": 120.0,
                    "geo_source": "fallback",
                }
        return {
            "authorized": False,
            "unauthorized_stop": speed_kmh < 2.0,
            "zone_name": "OFF_ROUTE_ZONE" if speed_kmh < 2.0 else "IN_TRANSIT",
            "distance_to_site_m": None,
            "geo_source": "fallback",
        }

    async def get_geo_sites(self) -> Dict[str, Any]:
        now = time.monotonic()
        if self._sites_cache is not None and now < self._sites_cache_expires:
            return {**self._sites_cache, "cached": True}

        url = f"{self._settings.geo_service_url}/api/geo/sites"
        try:
            async with httpx.AsyncClient(timeout=self._settings.service_timeout_seconds) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                raw = resp.json()
                sites = raw if isinstance(raw, list) else raw.get("sites", [])
                result = {"sites": sites, "geo_source": "live", "cached": False}
        except Exception as exc:
            LOGGER.warning("Geo sites unavailable at %s (%s); serving fallback sites", url, type(exc).__name__)
            result = {"sites": FALLBACK_GEO_SITES, "geo_source": "fallback", "cached": False}

        self._sites_cache = result
        self._sites_cache_expires = now + self._settings.geo_sites_cache_ttl_seconds
        return result
