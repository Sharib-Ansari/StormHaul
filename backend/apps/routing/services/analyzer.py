"""
End-to-end trip analysis orchestrator.

Connects verified truck routing -> checkpoint generation -> Open-Meteo weather ->
risk evaluation -> safety-gated ranking -> 0-48h corridor heatmap.
"""

from datetime import datetime, timedelta, timezone
import math

import httpx

from apps.routing.providers.selector import fetch_verified_truck_routes
from apps.routing.services.checkpoints import generate_checkpoints
from apps.routing.services.heatmap import (
    HEATMAP_HORIZON_HOURS,
    build_corridor_grid,
    build_heatmap_matrix,
)
from apps.routing.services.ranking import rank_routes
from apps.routing.services.risk_engine import (
    evaluate_checkpoint_risk,
    summarize_route_risk,
)
from apps.routing.services.weather import (
    align_weather_to_eta,
    fetch_open_meteo_forecasts,
)


def _compute_required_forecast_days(
    departure_utc: datetime,
    route_checkpoints: list[list[dict]],
    now_utc: datetime | None = None,
) -> int:
    """Determine how many Open-Meteo forecast days (1..16) are needed."""
    reference_now = now_utc or datetime.now(timezone.utc)
    max_eta = departure_utc + timedelta(hours=HEATMAP_HORIZON_HOURS)
    for checkpoints in route_checkpoints:
        if checkpoints:
            max_eta = max(max_eta, checkpoints[-1]["eta"])

    days_needed = math.ceil((max_eta - reference_now).total_seconds() / 86400.0) + 1
    return min(16, max(3, days_needed))


def _build_attributions(providers_used: list[str]) -> list[str]:
    attributions: list[str] = []
    if "tomtom" in providers_used:
        attributions.append("Routing & Search © TomTom")
    if "here" in providers_used:
        attributions.append("Fallback Truck Routing © HERE")
    attributions.append("Weather data by Open-Meteo.com (CC BY 4.0)")
    return attributions


def analyze_trip(
    origin: dict,
    destination: dict,
    departure_time: datetime,
    load_weight_lbs: float,
    checkpoint_interval_miles: int = 25,
    http_client: httpx.Client | None = None,
) -> dict:
    """
    Analyze up to 3 truck routes between origin and destination for weather risk.
    """
    dep_utc = (
        departure_time.replace(tzinfo=timezone.utc)
        if departure_time.tzinfo is None
        else departure_time.astimezone(timezone.utc)
    )

    # 1. Fetch up to 3 verified truck routes (TomTom primary + HERE fallback).
    routing_result = fetch_verified_truck_routes(
        origin=origin,
        destination=destination,
        departure_time=dep_utc,
        http_client=http_client,
    )
    raw_routes = routing_result["routes"]

    # 2. Generate route checkpoints & deduplicated 0-48h corridor grid.
    all_route_checkpoints = [
        generate_checkpoints(
            points=route["points"],
            departure_time=dep_utc,
            total_duration_seconds=route["duration_seconds"],
            interval_miles=checkpoint_interval_miles,
            time_anchors=route.get("time_anchors"),
            total_distance_miles=route["distance_miles"],
        )
        for route in raw_routes
    ]
    grid_points = build_corridor_grid(raw_routes)

    # 3. Deduplicate unique coordinates at 0.01° (~1.1 km) resolution and reuse
    # existing checkpoint coordinates for nearby heatmap corridor cells (<= 0.06°).
    unique_coords: list[tuple[float, float]] = []
    coord_to_index: dict[tuple[float, float], int] = {}

    def _register_coord(lat: float, lng: float) -> int:
        key = (round(lat, 2), round(lng, 2))
        if key not in coord_to_index:
            coord_to_index[key] = len(unique_coords)
            unique_coords.append(key)
        return coord_to_index[key]

    checkpoint_coord_indices: list[list[int]] = [
        [_register_coord(cp["lat"], cp["lng"]) for cp in cps]
        for cps in all_route_checkpoints
    ]

    checkpoint_keys_snapshot = list(unique_coords)

    def _register_heatmap_coord(lat: float, lng: float) -> int:
        key = (round(lat, 2), round(lng, 2))
        if key in coord_to_index:
            return coord_to_index[key]
        # Reuse nearest checkpoint forecast within ~4 miles (0.06°) before querying Open-Meteo again.
        best_idx = None
        best_dist = 0.061
        for cp_key in checkpoint_keys_snapshot:
            d = max(abs(cp_key[0] - lat), abs(cp_key[1] - lng))
            if d < best_dist:
                best_dist = d
                best_idx = coord_to_index[cp_key]
        if best_idx is not None:
            return best_idx
        return _register_coord(lat, lng)

    grid_coord_indices: list[int] = [
        _register_heatmap_coord(lat, lng) for lat, lng in grid_points
    ]

    forecast_days = _compute_required_forecast_days(dep_utc, all_route_checkpoints)
    weather_diagnostics: dict = {}
    forecasts = fetch_open_meteo_forecasts(
        coordinates=unique_coords,
        forecast_days=forecast_days,
        http_client=http_client,
        diagnostics=weather_diagnostics,
    )

    # 4. Evaluate weather risk at every checkpoint ETA and summarize each route.
    evaluated_routes: list[dict] = []
    for route_idx, (raw_route, cps, cp_indices) in enumerate(
        zip(raw_routes, all_route_checkpoints, checkpoint_coord_indices)
    ):
        evaluated_cps: list[dict] = []
        for cp, forecast_idx in zip(cps, cp_indices):
            aligned_weather = align_weather_to_eta(forecasts[forecast_idx], cp["eta"])
            risk = evaluate_checkpoint_risk(aligned_weather, load_weight_lbs)

            evaluated_cps.append(
                {
                    "index": cp["index"],
                    "mile_marker": cp["mile_marker"],
                    "segment_miles": cp["segment_miles"],
                    "lat": cp["lat"],
                    "lng": cp["lng"],
                    "elapsed_seconds": cp["elapsed_seconds"],
                    "eta": cp["eta"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "forecast_available": aligned_weather.get("forecast_available", False),
                    "weather": {
                        "wind_mph": aligned_weather.get("wind_mph"),
                        "wind_gusts_mph": aligned_weather.get("wind_gusts_mph"),
                        "rain_only_in_hr": aligned_weather.get("rain_in_hr"),
                        "showers_in_hr": aligned_weather.get("showers_in_hr"),
                        "liquid_rain_in_hr": (
                            risk["breakdown"]["liquid_rain_in_hr"]
                            if risk.get("breakdown")
                            else None
                        ),
                        "snow_in_hr": aligned_weather.get("snow_in_hr"),
                        "weather_code": aligned_weather.get("weather_code"),
                    },
                    "risk": {
                        "level": risk["level"],
                        "score": risk["score"],
                        "heatmap_intensity": risk["heatmap_intensity"],
                        "dominant_factor": risk["dominant_factor"],
                        "load_rule_applied": risk["load_rule_applied"],
                    },
                }
            )

        summary = summarize_route_risk(
            evaluated_cps,
            total_distance_miles=raw_route["distance_miles"],
        )
        summary["duration_seconds"] = raw_route["duration_seconds"]
        summary["eta"] = (
            dep_utc + timedelta(seconds=raw_route["duration_seconds"])
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

        evaluated_routes.append(
            {
                "id": raw_route["id"],
                "provider": raw_route["provider"],
                "label": raw_route["label"],
                "is_verified_truck_route": raw_route["is_verified_truck_route"],
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lng, lat] for lat, lng in raw_route["points"]],
                },
                "summary": summary,
                "checkpoints": evaluated_cps,
            }
        )

    # 5. Enforce No Travel & Unknown safety gates and rank routes.
    ranking_result = rank_routes(evaluated_routes)

    # 6. Build separate 0-48h corridor heatmap matrix.
    grid_forecasts = [forecasts[idx] for idx in grid_coord_indices]
    heatmap = build_heatmap_matrix(
        grid_points=grid_points,
        location_forecasts=grid_forecasts,
        departure_time=dep_utc,
        load_weight_lbs=load_weight_lbs,
    )

    weather_notice = (
        "Open-Meteo rate limit was reached while fetching some weather batches; "
        "unaffected checkpoints remain evaluated and unavailable segments are marked Unknown."
        if weather_diagnostics.get("rate_limited")
        else None
    )

    return {
        "inputs": {
            "origin": origin,
            "destination": destination,
            "departure_time": dep_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "load_weight_lbs": load_weight_lbs,
            "checkpoint_interval_miles": checkpoint_interval_miles,
        },
        "routing_provider_used": routing_result["routing_provider_used"],
        "route_count_notice": routing_result["route_count_notice"],
        "truck_mode_notice": routing_result["truck_mode_notice"],
        "vehicle_restriction_note": routing_result["vehicle_restriction_note"],
        "weather_notice": weather_notice,
        "recommendation_status": ranking_result["recommendation_status"],
        "recommended_route_id": ranking_result["recommended_route_id"],
        "has_no_safe_route": ranking_result["has_no_safe_route"],
        "has_insufficient_forecast_coverage": ranking_result[
            "has_insufficient_forecast_coverage"
        ],
        "recommendation_summary": ranking_result["recommendation_summary"],
        "attributions": _build_attributions(routing_result["providers_used"]),
        "routes": ranking_result["routes"],
        "heatmap": heatmap,
    }
