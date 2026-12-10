"""SQLAlchemy ORM models for AvatarX waste segregation, scanner, trip, telemetry, and alerts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SegregationRecord(Base):
    """Staff waste upload classification logged from Member 1's Vision Service."""

    __tablename__ = "segregation_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    waste_class: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bin_color: Mapped[str] = mapped_column(String(32), nullable=False)
    servo_angle: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    disposal_guide: Mapped[str] = mapped_column(Text, nullable=False, default="")
    vision_source: Mapped[str] = mapped_column(String(32), nullable=False, default="live")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ScannerEventRecord(Base):
    """Conveyor/roller scanner event pushed by roller-iot."""

    __tablename__ = "scanner_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    station_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    item_label: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bin_color: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    servo_angle: Mapped[int] = mapped_column(Integer, nullable=False)
    bin_fill_pct: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BinStatus(Base):
    """Latest fill percentage per (station_id, bin_color)."""

    __tablename__ = "bin_statuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bin_color: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    fill_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class TripRecord(Base):
    """Active or completed waste transport trip with pre-load dock weight."""

    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trip_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    truck_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    pre_load_kg: Mapped[float] = mapped_column(Float, nullable=False)
    dumpsite_id: Mapped[str] = mapped_column(String(64), nullable=False, default="SITE-01")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE", index=True)
    started_at: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TelemetryRecord(Base):
    """GPS + load-cell + tailgate telemetry sample from vehicle-iot."""

    __tablename__ = "telemetry_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    truck_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    trip_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    heading: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pre_load_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_load_kg: Mapped[float] = mapped_column(Float, nullable=False)
    tailgate_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    exit_fall_detected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    geo_zone_status: Mapped[str] = mapped_column(String(64), nullable=False, default="UNKNOWN")
    timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AlertRecord(Base):
    """Compliance, safety, and bin-capacity alerts broadcast over `/ws/alerts`."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="HIGH")
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="backend-api")
    truck_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    station_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    trip_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
