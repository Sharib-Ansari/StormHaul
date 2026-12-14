"""
Primary + fallback truck route selection and overlap deduplication.

Coordinates TomTom (primary) and HERE Routing v8 (fallback):
- Never substitutes passenger-car routes for truck routes.
- Deduplicates near-identical routes when combining primary and fallback results.
- Emits clear notices when fewer than 3 verified truck routes are available.
"""

from datetime import datetime

import httpx
from django.conf import settings

from apps.routing.exceptions import (
    ProviderConfigError,
    ProviderError,
    RouteNotFoundError,
)
from apps.routing.providers.here import fetch_here_truck_routes
from apps.routing.providers.tomtom import fetch_tomtom_truck_routes
from apps.routing.services.checkpoints import (
    build_cumulative_distances,
    haversine_miles,
    interpolate_point_at_distance,
)

GENERIC_TRUCK_RESTRICTION_NOTE = (
    "Generic commercial truck routing (travelMode=truck / transportMode=truck) "
    "honors standard truck road classifications, but without gross vehicle weight, "
    "height, width, length, and axle weight inputs it cannot verify bridge clearances "
    "or weight-restricted structures."
)


def _sample_route_signature(points: list[tuple[float, float]], sample_count: int = 8) -> list[tuple[float, float]]:
    """Sample evenly spaced points along a route to compare geometric overlap."""
    cumulative = build_cumulative_distances(points)
    total = cumulative[-1]
    if total <= 0.0:
        return [points[0]] * sample_count

    return [
        interpolate_point_at_distance(points, cumulative, total * (i / (sample_count - 1)))
        for i in range(sample_count)
    ]


def are_routes_overlapping(route_a: dict, route_b: dict) -> bool:
    """
    Detect whether two routes follow essentially the same corridor.

    Checks that total length differs by less than 2% and all sampled corridor
    points stay within 1.0 mile of each other.
    """
    dist_a = float(route_a["distance_miles"])
    dist_b = float(route_b["distance_miles"])
    max_dist = max(dist_a, dist_b, 1e-6)
    if abs(dist_a - dist_b) / max_dist > 0.02:
        return False

    sig_a = _sample_route_signature(route_a["points"])
    sig_b = _sample_route_signature(route_b["points"])
    distances = [
        haversine_miles(lat_a, lng_a, lat_b, lng_b)
        for (lat_a, lng_a), (lat_b, lng_b) in zip(sig_a, sig_b)
    ]
    avg_gap = sum(distances) / len(distances)
    max_gap = max(distances)
    return avg_gap < 0.75 and max_gap < 1.5


def deduplicate_routes(routes: list[dict], max_routes: int = 3) -> list[dict]:
    """Keep up to `max_routes` distinct non-overlapping routes in priority order."""
    unique: list[dict] = []
    for candidate in routes:
        if any(are_routes_overlapping(candidate, existing) for existing in unique):
            continue
        unique.append(candidate)
        if len(unique) >= max_routes:
            break
    return unique


def fetch_verified_truck_routes(
    origin: dict,
    destination: dict,
    departure_time: datetime,
    http_client: httpx.Client | None = None,
) -> dict:
    """
    Fetch up to 3 verified truck routes using TomTom primary and HERE fallback.
    """
    collected_routes: list[dict] = []
    providers_used: list[str] = []
    notices: list[str] = []
    tomtom_error: ProviderError | None = None
    here_error: ProviderError | None = None

    # Step 1: Primary truck routing via TomTom.
    try:
        tomtom_res = fetch_tomtom_truck_routes(
            origin=origin,
            destination=destination,
            departure_time=departure_time,
            http_client=http_client,
        )
        if tomtom_res["verified_routes"]:
            providers_used.append("tomtom")
            collected_routes.extend(tomtom_res["verified_routes"])
        notices.extend(tomtom_res["rejected_reasons"])
    except ProviderError as exc:
        tomtom_error = exc
        notices.append(f"Primary TomTom truck routing unavailable: {exc.message}")

    collected_routes = deduplicate_routes(collected_routes, max_routes=3)

    # Step 2: Trigger HERE fallback if TomTom failed or produced fewer than 3 verified routes.
    here_configured = bool(getattr(settings, "HERE_API_KEY", ""))
    needs_fallback = (tomtom_error is not None) or (len(collected_routes) < 3)
    if needs_fallback:
        if here_configured:
            try:
                here_res = fetch_here_truck_routes(
                    origin=origin,
                    destination=destination,
                    departure_time=departure_time,
                    http_client=http_client,
                )
                if here_res["verified_routes"]:
                    if "here" not in providers_used:
                        providers_used.append("here")
                    collected_routes = deduplicate_routes(
                        collected_routes + here_res["verified_routes"],
                        max_routes=3,
                    )
                notices.extend(here_res["rejected_reasons"])
            except ProviderError as exc:
                here_error = exc
                notices.append(f"HERE truck-routing fallback unavailable: {exc.message}")
        elif tomtom_error is not None:
            here_error = ProviderConfigError(
                provider="here",
                message="HERE truck-routing fallback is not configured (HERE_API_KEY unset in backend/.env).",
            )

    # Step 3: If zero verified routes exist, raise an actionable, cleanly categorized error.
    if not collected_routes:
        if isinstance(tomtom_error, RouteNotFoundError):
            fallback_note = None
            if isinstance(here_error, ProviderConfigError):
                fallback_note = here_error.message
            elif here_error is not None:
                fallback_note = f"HERE fallback status: {here_error.message}"
            raise RouteNotFoundError(
                provider="tomtom",
                message=tomtom_error.message,
                error_code=tomtom_error.error_code,
                status_code=tomtom_error.status_code,
                fallback_note=fallback_note,
            )

        if tomtom_error and here_error:
            raise ProviderError(
                provider="tomtom+here" if here_configured else tomtom_error.provider,
                status_code=tomtom_error.status_code,
                message=tomtom_error.message,
                error_code=tomtom_error.error_code,
                fallback_note=here_error.message,
            )
        if tomtom_error:
            raise tomtom_error
        if here_error:
            raise here_error
        raise ProviderError(
            provider="tomtom+here",
            status_code=502,
            message=(
                "No verified truck routes were returned for this origin and destination. "
                + (" ".join(notices) if notices else "")
            ).strip(),
        )

    route_count_notice = None
    if len(collected_routes) < 3:
        route_count_notice = (
            f"Only {len(collected_routes)} distinct verified truck route(s) available "
            "for this corridor; non-truck segments and duplicate paths were excluded."
        )

    truck_mode_notice = " ".join(notices) if notices else None

    return {
        "routes": collected_routes,
        "providers_used": providers_used,
        "routing_provider_used": "+".join(providers_used),
        "route_count_notice": route_count_notice,
        "truck_mode_notice": truck_mode_notice,
        "vehicle_restriction_note": GENERIC_TRUCK_RESTRICTION_NOTE,
    }
