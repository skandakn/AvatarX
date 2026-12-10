"""Automated tests for AvatarX geo-dumpsite suitability scoring and geofencing."""

from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_health() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "geo-dumpsite"
    assert data["port"] == 8002


def test_recommend_sites_returns_top_5_and_geojson() -> None:
    resp = client.post(
        "/api/geo/recommend-sites",
        json={"lat": 12.9716, "lng": 77.5946, "radius_km": 15.0, "use_osm": False},
    )
    assert resp.status_code == 200
    body = resp.json()

    assert body["compute_ms"] < 2000.0
    assert len(body["sites"]) == 5

    scores = [s["suitability_score"] for s in body["sites"]]
    assert scores == sorted(scores, reverse=True)

    for site in body["sites"]:
        assert 0.0 <= site["suitability_score"] <= 100.0
        assert site["nearest_water_km"] >= 1.0
        assert site["pop_density_per_km2"] <= 4500.0
        assert "nearest_residential_km" in site
        assert "distance_from_origin_km" in site

    assert body["geojson"]["sites"]["type"] == "FeatureCollection"
    assert len(body["geojson"]["sites"]["features"]) == 5
    assert body["geojson"]["heatmap_grid"]["type"] == "FeatureCollection"
    assert body["geojson"]["exclusion_zones"]["type"] == "FeatureCollection"


def test_check_location_authorized_vs_illegal_dumping() -> None:
    rec = client.post(
        "/api/geo/recommend-sites",
        json={"lat": 12.9716, "lng": 77.5946, "radius_km": 15.0},
    ).json()
    top_site = rec["sites"][0]

    # 1. Inside authorized dumpsite geofence -> no alert
    ok_resp = client.post(
        "/api/geo/check-location",
        json={
            "truck_id": "VAN-01",
            "lat": top_site["lat"],
            "lng": top_site["lng"],
            "speed_kmh": 0.0,
            "stop_duration_sec": 120,
            "tailgate_open": True,
        },
    )
    assert ok_resp.status_code == 200
    ok_data = ok_resp.json()
    assert ok_data["authorized_zone"] is True
    assert ok_data["illegal_dump_alert"] is False

    # 2. Stopped > 60s in dense urban core outside dumpsite -> illegal dump alert
    bad_resp = client.post(
        "/api/geo/check-location",
        json={
            "truck_id": "VAN-01",
            "lat": 12.9716,
            "lng": 77.5946,
            "speed_kmh": 0.0,
            "stop_duration_sec": 95,
            "tailgate_open": False,
        },
    )
    assert bad_resp.status_code == 200
    bad_data = bad_resp.json()
    assert bad_data["authorized_zone"] is False
    assert bad_data["population_risk"] == "HIGH"
    assert bad_data["illegal_dump_alert"] is True

    # 3. Normal moving transit -> no alert
    move_resp = client.post(
        "/api/geo/check-location",
        json={
            "truck_id": "VAN-01",
            "lat": 12.9716,
            "lng": 77.5946,
            "speed_kmh": 34.0,
            "stop_duration_sec": 0,
            "tailgate_open": False,
        },
    )
    assert move_resp.status_code == 200
    assert move_resp.json()["illegal_dump_alert"] is False
