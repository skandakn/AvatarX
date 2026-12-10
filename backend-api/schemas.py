"""Pydantic request and response schemas for AvatarX backend-api."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ScannerEventCreate(BaseModel):
    station_id: str = Field(..., min_length=1, max_length=64)
    item_label: str = Field(..., min_length=1, max_length=120)
    confidence: float = Field(..., ge=0.0, le=1.0)
    bin_color: str = Field(..., min_length=1, max_length=32)
    servo_angle: int = Field(..., ge=0, le=360)
    bin_fill_pct: float = Field(..., ge=0.0, le=100.0)
    timestamp: str


class TripStartRequest(BaseModel):
    trip_id: str = Field(..., min_length=1, max_length=64)
    truck_id: str = Field(..., min_length=1, max_length=64)
    pre_load_kg: float = Field(..., gt=0.0)
    dumpsite_id: str = Field(default="SITE-01", min_length=1, max_length=64)
    timestamp: Optional[str] = None


class TelemetryIngestRequest(BaseModel):
    truck_id: str = Field(..., min_length=1, max_length=64)
    trip_id: Optional[str] = Field(default=None, max_length=64)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    speed_kmh: float = Field(default=0.0, ge=0.0)
    heading: float = Field(default=0.0, ge=0.0, le=360.0)
    pre_load_kg: Optional[float] = Field(default=None, gt=0.0)
    current_load_kg: float = Field(..., ge=0.0)
    tailgate_open: bool = False
    exit_fall_detected: bool = False
    alert_type: Optional[str] = None
    timestamp: Optional[str] = None


class AlertResponse(BaseModel):
    id: int
    alert_type: str
    severity: str
    source: str
    truck_id: Optional[str] = None
    station_id: Optional[str] = None
    trip_id: Optional[str] = None
    message: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    acknowledged: bool
    acknowledged_at: Optional[str] = None
    created_at: str


class AcknowledgeResponse(BaseModel):
    status: str
    alert: AlertResponse
