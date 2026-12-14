"""
TomTom primary commercial truck routing client.

Important design constraints:
- Uses travelMode=truck WITHOUT passing cargo load_weight_lbs as vehicleWeight
  (gross vehicle weight is distinct from payload weight).
- Requests sectionType=travelMode and rejects any route containing non-truck
  sections (such as travelMode="other") instead of silently treating them as
  verified truck routes.
"""

from datetime import datetime, timezone
import logging

import httpx
from django.conf import settings

from apps.routing.exceptions import (
    ProviderConfigError,
    ProviderTimeoutError,
    ProviderUpstreamError,
    RouteNotFoundError,
)

logger = logging.getLogger(__name__)

TOMTOM_ROUTING_BASE_URL = "https://api.tomtom.com/routing/1/calculateRoute"
METERS_PER_MILE = 1609.344


def validate_tomtom_truck_sections(route: dict) -> tuple[bool, list[str]]:
    """
    Verify that every TRAVEL_MODE section in a TomTom route explicitly reports 'truck'.

    Per TomTom's Routing API docs, travelMode='other' indicates the requested truck
    mode is not permissible on that segment.
    """
    sections = route.get("sections", [])
    travel_mode_sections = [
        sec for sec in sections if sec.get("sectionType") == "TRAVEL_MODE"
    ]

    if not travel_mode_sections:
        return (
            False,
            ["TomTom response did not include TRAVEL_MODE verification sections."],
        )

    issues: list[str] = []
    for idx, section in enumerate(travel_mode_sections):
        mode = section.get("travelMode")
        if mode != "truck":
            issues.append(
                f"Segment {idx + 1} reported travelMode='{mode}' instead of 'truck'."
            )

    return (len(issues) == 0, issues)


def _extract_time_anchors(route: dict) -> list[tuple[float, float]]:
    """Convert TomTom guidance instructions into (distance_miles, elapsed_seconds) anchors."""
    guidance = route.get("guidance") or {}
    instructions = guidance.get("instructions") or []
    anchors: list[tuple[float, float]] = []

    for step in instructions:
        offset_m = step.get("routeOffsetInMeters")
        elapsed_s = step.get("travelTimeInSeconds")
        if offset_m is not None and elapsed_s is not None:
            anchors.append((float(offset_m) / METERS_PER_MILE, float(elapsed_s)))
    return anchors


def _format_duration_compact(duration_seconds: int) -> str:
    total_minutes = max(1, round(duration_seconds / 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    return f"{hours}h {minutes}m"


def _extract_primary_road(route: dict, total_length_meters: float) -> str | None:
    """Select the highway/road covering the longest cumulative distance along the route."""
    guidance = route.get("guidance") or {}
    instructions = guidance.get("instructions") or []
    if not instructions:
        return None

    road_distances: dict[str, float] = {}
    first_road: str | None = None

    for idx, step in enumerate(instructions):
        road_numbers = step.get("roadNumbers") or []
        if not road_numbers:
            continue
        road = str(road_numbers[0])
        if first_road is None:
            first_road = road

        start_offset = step.get("routeOffsetInMeters")
        if start_offset is None:
            continue

        if (
            idx + 1 < len(instructions)
            and instructions[idx + 1].get("routeOffsetInMeters") is not None
        ):
            end_offset = float(instructions[idx + 1]["routeOffsetInMeters"])
        else:
            end_offset = float(total_length_meters)

        span = max(0.0, end_offset - float(start_offset))
        road_distances[road] = road_distances.get(road, 0.0) + span

    if road_distances:
        return max(road_distances, key=road_distances.get)
    return first_road


def _extract_route_label(
    route: dict,
    index: int,
    distance_miles: float,
    duration_seconds: int,
) -> str:
    """Build a unique readable label using route index, primary highway, distance, and duration."""
    primary_road = _extract_primary_road(route, distance_miles * METERS_PER_MILE)
    dur_text = _format_duration_compact(duration_seconds)
    if primary_road:
        return f"Route {index} (via {primary_road} · {distance_miles:.1f} mi · {dur_text})"
    return f"Route {index} (TomTom Truck · {distance_miles:.1f} mi · {dur_text})"


def _parse_tomtom_route(route: dict, index: int) -> dict | None:
    points: list[tuple[float, float]] = []
    for leg in route.get("legs", []):
        for pt in leg.get("points", []):
            lat = pt.get("latitude")
            lng = pt.get("longitude")
            if lat is not None and lng is not None:
                points.append((float(lat), float(lng)))

    if len(points) < 2:
        return None

    summary = route.get("summary") or {}
    length_meters = summary.get("lengthInMeters")
    duration_seconds = summary.get("travelTimeInSeconds")
    if length_meters is None or duration_seconds is None:
        return None

    distance_miles = float(length_meters) / METERS_PER_MILE
    duration_int = int(duration_seconds)
    is_verified, section_issues = validate_tomtom_truck_sections(route)

    return {
        "id": f"tomtom_route_{index}",
        "provider": "tomtom",
        "label": _extract_route_label(route, index, distance_miles, duration_int),
        "points": points,
        "distance_miles": distance_miles,
        "duration_seconds": duration_int,
        "time_anchors": _extract_time_anchors(route),
        "is_verified_truck_route": is_verified,
        "section_issues": section_issues,
    }


def fetch_tomtom_truck_routes(
    origin: dict,
    destination: dict,
    departure_time: datetime,
    http_client: httpx.Client | None = None,
) -> dict:
    """
    Request up to 3 truck routes (1 primary + maxAlternatives=2) from TomTom.

    Returns a dictionary containing `verified_routes` and `rejected_reasons` so
    the orchestrator knows whether to trigger the HERE truck-routing fallback.
    """
    api_key = getattr(settings, "TOMTOM_API_KEY", "")
    if not api_key:
        raise ProviderConfigError(
            provider="tomtom",
            message=(
                "TOMTOM_API_KEY is not configured in backend/.env. "
                "Add a TomTom Developer API key for primary truck routing."
            ),
        )

    dep_utc = (
        departure_time.replace(tzinfo=timezone.utc)
        if departure_time.tzinfo is None
        else departure_time.astimezone(timezone.utc)
    )
    depart_at_iso = dep_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    coords_segment = (
        f"{origin['lat']},{origin['lng']}:{destination['lat']},{destination['lng']}"
    )
    url = f"{TOMTOM_ROUTING_BASE_URL}/{coords_segment}/json"
    params = {
        "key": api_key,
        "travelMode": "truck",
        "maxAlternatives": 2,
        "departAt": depart_at_iso,
        "traffic": "true",
        "instructionsType": "text",
        "sectionType": "travelMode",
    }

    try:
        if http_client is not None:
            response = http_client.get(url, params=params, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as client:
                response = client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        logger.warning("TomTom routing request timed out.")
        raise ProviderTimeoutError(
            provider="tomtom",
            message="TomTom routing request timed out. Please retry shortly.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code
        detailed_code = ""
        detail = ""
        try:
            err_json = exc.response.json()
            detailed_err = err_json.get("detailedError") or {}
            detailed_code = str(detailed_err.get("code") or "")
            detail = str(
                detailed_err.get("message")
                or (err_json.get("error") or {}).get("description")
                or ""
            )
        except ValueError:
            pass

        # Log sanitized technical diagnostics without exposing API keys or URL query strings.
        logger.warning(
            "TomTom routing HTTP %s (code=%s): %s",
            status_code,
            detailed_code or "unknown",
            detail or "no detail",
        )

        lower_detail = detail.lower()
        upper_code = detailed_code.upper()

        if status_code in (401, 403) and (
            "key" in lower_detail
            or "auth" in lower_detail
            or "forbidden" in lower_detail
            or status_code == 401
        ):
            raise ProviderUpstreamError(
                provider="tomtom",
                message=(
                    "TomTom routing authentication failed. Verify TOMTOM_API_KEY "
                    "and Routing API permissions in backend/.env."
                ),
                error_code="TOMTOM_AUTH_ERROR",
            ) from exc

        if (
            upper_code == "NO_ROUTE_FOUND"
            or "no_route_found" in lower_detail
            or "no valid route" in lower_detail
            or "different products" in lower_detail
        ):
            raise RouteNotFoundError(
                provider="tomtom",
                message=(
                    "No valid truck route could be found between these locations. "
                    "They may not be connected by a routable road network or may be "
                    "outside supported routing coverage."
                ),
                error_code="NO_ROUTE_FOUND",
            ) from exc

        if (
            upper_code in ("MAP_MATCHING_FAILURE", "OUT_OF_COVERAGE")
            or "outside" in lower_detail
            or "coverage" in lower_detail
            or "map" in lower_detail
        ):
            raise RouteNotFoundError(
                provider="tomtom",
                message=(
                    "One or both locations appear to be outside supported truck "
                    "routing coverage."
                ),
                error_code="ROUTING_COVERAGE_LIMITATION",
            ) from exc

        raise ProviderUpstreamError(
            provider="tomtom",
            message=f"TomTom routing service failed (HTTP {status_code}).",
            error_code="UPSTREAM_SERVICE_ERROR",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("TomTom routing returned an invalid response: %s", type(exc).__name__)
        raise ProviderUpstreamError(
            provider="tomtom",
            message="TomTom routing returned an invalid response.",
        ) from exc

    verified_routes: list[dict] = []
    rejected_reasons: list[str] = []

    for idx, raw_route in enumerate(payload.get("routes", []), start=1):
        parsed = _parse_tomtom_route(raw_route, idx)
        if parsed is None:
            rejected_reasons.append(f"TomTom route {idx} had incomplete geometry or summary.")
            continue

        if parsed["is_verified_truck_route"]:
            verified_routes.append(parsed)
        else:
            rejected_reasons.append(
                f"TomTom route {idx} excluded from verified truck routes: "
                + "; ".join(parsed["section_issues"])
            )

    return {
        "provider": "tomtom",
        "verified_routes": verified_routes,
        "rejected_reasons": rejected_reasons,
    }
