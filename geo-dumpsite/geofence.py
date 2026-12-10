"""Anti-illegal-dumping geofence and population-risk evaluator."""

from typing import Any, Dict

from config import Settings
from spatial_engine import SpatialSiteEngine, _haversine_km, _point_gdf, estimate_pop_density


class GeofenceChecker:
    """Evaluates truck GPS telemetry against authorized dumpsite geofences and population risk."""

    def __init__(self, engine: SpatialSiteEngine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings

    def _ensure_initialized(self, lat: float, lng: float) -> None:
        """Ensure candidate sites and population hubs exist before checking a coordinate."""
        if not self.engine.latest_sites:
            self.engine.recommend_sites(
                lat=lat,
                lng=lng,
                radius_km=self.settings.default_radius_km,
                use_osm=False,
            )

    @staticmethod
    def _classify_population_risk(pop_density: float) -> str:
        if pop_density >= 3000.0:
            return "HIGH"
        if pop_density >= 1000.0:
            return "MEDIUM"
        return "LOW"

    def check_location(
        self,
        truck_id: str,
        lat: float,
        lng: float,
        speed_kmh: float,
        stop_duration_sec: int,
        tailgate_open: bool,
        weight_dropped: bool = False,
    ) -> Dict[str, Any]:
        """Check whether vehicle state indicates authorized transit or illegal dumping."""
        self._ensure_initialized(lat, lng)

        nearest = min(
            self.engine.latest_sites,
            key=lambda site: _haversine_km(lat, lng, site["lat"], site["lng"]),
        )
        dist_km = _haversine_km(lat, lng, nearest["lat"], nearest["lng"])
        geofence_km = nearest.get("geofence_radius_m", 500) / 1000.0
        authorized_zone = dist_km <= geofence_km

        pt_m = _point_gdf(lat, lng).geometry.iloc[0]
        pop_density = estimate_pop_density(pt_m, self.engine.latest_hubs)
        pop_risk = self._classify_population_risk(pop_density)

        illegal_dump_alert = False
        reason = "Vehicle in normal transit."

        if authorized_zone:
            reason = f"Inside authorized geofence ({nearest['site_id']})."
        elif weight_dropped:
            illegal_dump_alert = True
            reason = (
                f"CRITICAL: Load weight dropped outside authorized dumpsite "
                f"in {pop_risk} population-risk zone ({pop_density} people/km2)."
            )
        elif tailgate_open:
            illegal_dump_alert = True
            reason = (
                f"ALERT: Tailgate opened outside authorized dumpsite "
                f"({round(dist_km, 2)} km from {nearest['site_id']}, {pop_risk} risk)."
            )
        elif stop_duration_sec > self.settings.max_stop_seconds and speed_kmh < 2.0:
            illegal_dump_alert = True
            reason = (
                f"ALERT: Unauthorized stop ({stop_duration_sec}s) in {pop_risk} "
                f"population-risk area ({pop_density} people/km2) outside dumpsite geofence."
            )

        return {
            "truck_id": truck_id,
            "authorized_zone": authorized_zone,
            "nearest_site": nearest["site_id"],
            "nearest_site_name": nearest["name"],
            "nearest_site_distance_km": round(dist_km, 3),
            "population_risk": pop_risk,
            "pop_density_per_km2": pop_density,
            "illegal_dump_alert": illegal_dump_alert,
            "reason": reason,
        }
