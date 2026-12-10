"""FastAPI microservice for AvatarX geospatial dumpsite scoring and geofencing."""

from typing import Any, Dict, List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from config import get_settings
from geofence import GeofenceChecker
from spatial_engine import SpatialSiteEngine


settings = get_settings()
spatial_engine = SpatialSiteEngine(settings)
geofence_checker = GeofenceChecker(spatial_engine, settings)

app = FastAPI(
    title="AvatarX Geo-Dumpsite Service",
    description="Population-density dumping site recommender and anti-illegal-dumping geofencer.",
    version="1.0.0",
)

if settings.enable_cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


class RecommendSitesRequest(BaseModel):
    """Input center or bounding box for dumping site suitability scoring."""

    lat: Optional[float] = Field(default=None, description="Center latitude")
    lng: Optional[float] = Field(default=None, description="Center longitude")
    radius_km: float = Field(default=15.0, ge=2.0, le=100.0)
    bbox: Optional[List[float]] = Field(
        default=None,
        description="Optional [min_lng, min_lat, max_lng, max_lat] bounding box",
    )
    use_osm: bool = Field(
        default=False,
        description="Query live Overpass/OSMnx features (falls back to cached grid if slow/offline)",
    )


class CheckLocationRequest(BaseModel):
    """Vehicle GPS + tailgate telemetry payload for geofence evaluation."""

    truck_id: str = "VAN-01"
    lat: float
    lng: float
    speed_kmh: float = 0.0
    stop_duration_sec: int = 0
    tailgate_open: bool = False
    weight_dropped: bool = False


@app.get("/health")
def health() -> Dict[str, Any]:
    """Service health endpoint."""
    return {
        "status": "ok",
        "service": "geo-dumpsite",
        "port": settings.port,
        "cached_sites": len(spatial_engine.latest_sites),
    }


@app.get("/api/geo/sites")
def get_default_sites() -> Dict[str, Any]:
    """Return cached or default Top 5 population-safe dumping sites."""
    if not spatial_engine.latest_sites:
        return spatial_engine.recommend_sites(
            lat=settings.default_lat,
            lng=settings.default_lng,
            radius_km=settings.default_radius_km,
            use_osm=False,
        )
    return {
        "origin": {
            "lat": spatial_engine.latest_center[0],
            "lng": spatial_engine.latest_center[1],
            "radius_km": settings.default_radius_km,
        },
        "sites": spatial_engine.latest_sites,
    }


@app.post("/api/geo/recommend-sites")
def recommend_sites(req: RecommendSitesRequest) -> Dict[str, Any]:
    """Evaluate population density, water buffers (>=1km), and road access to rank Top 5 sites."""
    lat = req.lat if req.lat is not None else settings.default_lat
    lng = req.lng if req.lng is not None else settings.default_lng
    radius_km = req.radius_km

    if req.bbox and len(req.bbox) == 4:
        min_lng, min_lat, max_lng, max_lat = req.bbox
        lat = (min_lat + max_lat) / 2.0
        lng = (min_lng + max_lng) / 2.0

    return spatial_engine.recommend_sites(
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        use_osm=req.use_osm,
    )


@app.post("/api/geo/check-location")
def check_location(req: CheckLocationRequest) -> Dict[str, Any]:
    """Check if truck is inside an authorized dumpsite or illegally stopped/dumping."""
    return geofence_checker.check_location(
        truck_id=req.truck_id,
        lat=req.lat,
        lng=req.lng,
        speed_kmh=req.speed_kmh,
        stop_duration_sec=req.stop_duration_sec,
        tailgate_open=req.tailgate_open,
        weight_dropped=req.weight_dropped,
    )
