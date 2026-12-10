#!/usr/bin/env python3
"""Populate AvatarX SQLite database with realistic demo trips, bins, segregation records, and alerts."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from database import SessionLocal, init_db
from models import AlertRecord, BinStatus, ScannerEventRecord, SegregationRecord, TripRecord


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.query(TripRecord).count() > 0:
            print("Database already contains seeded data; skipping duplicate seed.")
            return

        now = datetime.now(timezone.utc)

        trips = [
            TripRecord(
                trip_id="TRIP-101",
                truck_id="VAN-01",
                pre_load_kg=150.0,
                dumpsite_id="SITE-01",
                status="ACTIVE",
                started_at=(now - timedelta(minutes=25)).isoformat(),
            ),
            TripRecord(
                trip_id="TRIP-102",
                truck_id="VAN-02",
                pre_load_kg=210.5,
                dumpsite_id="SITE-02",
                status="ACTIVE",
                started_at=(now - timedelta(minutes=12)).isoformat(),
            ),
        ]
        db.add_all(trips)

        bins = [
            BinStatus(station_id="ROLLER-01", bin_color="YELLOW", fill_pct=88.5),
            BinStatus(station_id="ROLLER-01", bin_color="RED", fill_pct=54.0),
            BinStatus(station_id="ROLLER-01", bin_color="WHITE", fill_pct=31.0),
            BinStatus(station_id="ROLLER-01", bin_color="BLUE", fill_pct=42.5),
            BinStatus(station_id="ROLLER-01", bin_color="GREEN", fill_pct=67.0),
        ]
        db.add_all(bins)

        scanner_events = [
            ScannerEventRecord(
                station_id="ROLLER-01",
                item_label="surgical_mask",
                confidence=0.94,
                bin_color="YELLOW",
                servo_angle=35,
                bin_fill_pct=88.5,
                timestamp=(now - timedelta(minutes=4)).isoformat(),
            ),
            ScannerEventRecord(
                station_id="ROLLER-01",
                item_label="iv_tube",
                confidence=0.91,
                bin_color="RED",
                servo_angle=80,
                bin_fill_pct=54.0,
                timestamp=(now - timedelta(minutes=3)).isoformat(),
            ),
            ScannerEventRecord(
                station_id="ROLLER-01",
                item_label="syringe",
                confidence=0.96,
                bin_color="WHITE",
                servo_angle=125,
                bin_fill_pct=31.0,
                timestamp=(now - timedelta(minutes=2)).isoformat(),
            ),
            ScannerEventRecord(
                station_id="ROLLER-01",
                item_label="glass_vial",
                confidence=0.92,
                bin_color="BLUE",
                servo_angle=160,
                bin_fill_pct=42.5,
                timestamp=(now - timedelta(minutes=1)).isoformat(),
            ),
        ]
        db.add_all(scanner_events)

        seg_records = [
            SegregationRecord(
                filename="ward4_cotton.jpg",
                waste_class="blooded_cotton",
                confidence=0.95,
                bin_color="YELLOW",
                servo_angle=35,
                disposal_guide="Deposit in YELLOW biohazard bag for autoclave/incineration.",
                vision_source="seed",
            ),
            SegregationRecord(
                filename="icu_syringe.jpg",
                waste_class="syringe",
                confidence=0.97,
                bin_color="WHITE",
                servo_angle=125,
                disposal_guide="Drop directly into puncture-proof WHITE sharps container.",
                vision_source="seed",
            ),
        ]
        db.add_all(seg_records)

        alerts = [
            AlertRecord(
                alert_type="BIN_FULL_ALERT",
                severity="WARNING",
                source="roller-iot",
                station_id="ROLLER-01",
                message="ROLLER-01 YELLOW bin at 88.5% capacity",
                metadata_json=json.dumps({"bin_color": "YELLOW", "bin_fill_pct": 88.5}),
                acknowledged=False,
            ),
            AlertRecord(
                alert_type="WEIGHT_VARIANCE_ALERT",
                severity="HIGH",
                source="vehicle-iot",
                truck_id="VAN-01",
                trip_id="TRIP-101",
                message="VAN-01 load variance 4.7% (pre=150.0kg, now=143.0kg) outside authorized dumpsite",
                metadata_json=json.dumps({"pre_load_kg": 150.0, "current_load_kg": 143.0}),
                acknowledged=False,
            ),
        ]
        db.add_all(alerts)

        db.commit()
        print("Seeded AvatarX demo database successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
