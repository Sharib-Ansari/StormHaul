"""
Deduplicated corridor grid & 0-48h weather heatmap builder.

Important separation of concerns:
- Corridor heatmap points exist solely for the 0-48h visual weather overlay.
- They are kept completely independent from checkpoint ETAs and route rankings.
- Unknown cells store None in `weights` so they are rendered separately from
  Low (0.00) weather.
"""

from datetime import datetime, timedelta, timezone

from apps.routing.services.risk_engine import evaluate_checkpoint_risk
from apps.routing.services.weather import align_weather_to_eta

HEATMAP_HORIZON_HOURS = 48


def build_corridor_grid(
    routes: list[dict],
    max_points: int = 140,
) -> list[tuple[float, float]]:
    """
    Build an adaptive, deduplicated list of (lat, lng) points covering all route corridors.

    Overlapping route segments snap into the same grid cell so shared interstates
    are only fetched once from Open-Meteo.
    """
    all_points: list[tuple[float, float]] = [
        pt for route in routes for pt in route.get("points", [])
    ]
    if not all_points:
        return []

    lats = [pt[0] for pt in all_points]
    lngs = [pt[1] for pt in all_points]
    corridor_span = max(max(lats) - min(lats), max(lngs) - min(lngs))

    # Scale initial cell size gently with corridor size (0.20° local -> 0.45° cross-country).
    cell_size = max(0.20, min(0.45, corridor_span / 35.0 if corridor_span > 0 else 0.20))

    selected: list[tuple[float, float]] = []
    for _ in range(6):
        buckets: dict[tuple[int, int], tuple[float, float]] = {}
        for lat, lng in all_points:
            cell = (int(round(lat / cell_size)), int(round(lng / cell_size)))
            if cell not in buckets:
                buckets[cell] = (round(lat, 5), round(lng, 5))
        selected = list(buckets.values())
        if len(selected) <= max_points:
            break
        cell_size *= 1.35

    if len(selected) > max_points:
        step = len(selected) / max_points
        selected = [selected[int(i * step)] for i in range(max_points)]

    return selected


def build_heatmap_matrix(
    grid_points: list[tuple[float, float]],
    location_forecasts: list[dict],
    departure_time: datetime,
    load_weight_lbs: float,
) -> dict:
    """
    Build the 0-48 hour corridor risk matrix relative to `departure_time`.

    Intensity values follow the approved scale:
    Low=0.00, Moderate=0.25, High=0.50, Severe=0.75, No Travel=1.00, Unknown=None.
    """
    dep_utc = (
        departure_time.replace(tzinfo=timezone.utc)
        if departure_time.tzinfo is None
        else departure_time.astimezone(timezone.utc)
    )
    hours = list(range(HEATMAP_HORIZON_HOURS + 1))

    weights_matrix: list[list[float | None]] = []
    out_of_horizon_hours: set[int] = set()

    for forecast in location_forecasts:
        point_weights: list[float | None] = []
        for hour_offset in hours:
            target_time = dep_utc + timedelta(hours=hour_offset)
            aligned = align_weather_to_eta(forecast, target_time)
            risk = evaluate_checkpoint_risk(aligned, load_weight_lbs)
            intensity = risk["heatmap_intensity"]
            point_weights.append(intensity)
            if intensity is None:
                out_of_horizon_hours.add(hour_offset)
        weights_matrix.append(point_weights)

    return {
        "start_time": dep_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hours": hours,
        # MapLibre expects GeoJSON coordinate order: [lng, lat].
        "points": [[lng, lat] for lat, lng in grid_points],
        "weights": weights_matrix,
        "out_of_horizon_hours": sorted(out_of_horizon_hours),
    }
