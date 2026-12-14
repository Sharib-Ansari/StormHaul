"""
HERE Routing API v8 commercial truck fallback client.

Limitations documented per Phase 0:
- Uses generic `transportMode=truck` without inventing gross vehicle weight,
  height, width, length, or axle weight from cargo load_weight_lbs alone.
- Therefore, generic truck routing cannot verify physical bridge clearance or
  weight-limit restrictions when full vehicle dimensions are unavailable.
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
from apps.routing.providers.flexpolyline import decode_flexpolyline

logger = logging.getLogger(__name__)

HERE_ROUTING_URL = "https://router.hereapi.com/v8/routes"
METERS_PER_MILE = 1609.344

# Notices indicating a returned route violated or bypassed truck restrictions.
BLOCKING_NOTICE_CODES = {
    "violatedBlockedRoad",
    "violatedTruckRestriction",
    "violatedVehicleRestriction",
}


def _has_blocking_truck_notice(section: dict) -> tuple[bool, list[str]]:
    issues: list[str] = []
    for notice in section.get("notices", []):
        code = notice.get("code", "")
        severity = notice.get("severity", "")
        if code in BLOCKING_NOTICE_CODES or severity == "critical":
            issues.append(notice.get("title") or code or "Critical truck restriction notice.")
    return (len(issues) > 0, issues)


def _extract_here_spans_anchors(
    sections: list[dict],
) -> list[tuple[float, float]]:
    """Build cumulative (distance_miles, elapsed_seconds) anchors from HERE spans."""
    anchors: list[tuple[float, float]] = []
    cum_meters = 0.0
    cum_seconds = 0.0

    for section in sections:
        spans = section.get("spans") or []
        if spans:
            for span in spans:
                length_m = float(span.get("length") or 0.0)
                duration_s = float(span.get("duration") or 0.0)
                cum_meters += length_m
                cum_seconds += duration_s
                anchors.append((cum_meters / METERS_PER_MILE, cum_seconds))
        else:
            summary = section.get("summary") or {}
            cum_meters += float(summary.get("length") or 0.0)
            cum_seconds += float(summary.get("duration") or 0.0)
            anchors.append((cum_meters / METERS_PER_MILE, cum_seconds))

    return anchors


def _parse_here_route(route: dict, index: int) -> dict | None:
    sections = route.get("sections", [])
    if not sections:
        return None

    points: list[tuple[float, float]] = []
    total_meters = 0.0
    total_seconds = 0
    labels: list[str] = []
    issues: list[str] = []

    for section in sections:
        if section.get("type") not in (None, "vehicle"):
            continue
        if section.get("transport", {}).get("mode", "truck") != "truck":
            issues.append("HERE section transport mode is not 'truck'.")

        blocked, notice_msgs = _has_blocking_truck_notice(section)
        if blocked:
            issues.extend(notice_msgs)

        encoded_poly = section.get("polyline")
        if encoded_poly:
            decoded = decode_flexpolyline(encoded_poly)
            if points and decoded and points[-1] == decoded[0]:
                points.extend(decoded[1:])
            else:
                points.extend(decoded)

        summary = section.get("summary") or {}
        total_meters += float(summary.get("length") or 0.0)
        total_seconds += int(summary.get("duration") or 0)

        for label_item in section.get("routeLabels", []):
            name = label_item.get("name")
            if name and name not in labels:
                labels.append(name)

    if len(points) < 2 or total_meters <= 0.0:
        return None

    route_label = (
        f"Route {index} (via {labels[0]})"
        if labels
        else f"Route {index} (HERE Truck)"
    )

    return {
        "id": f"here_route_{index}",
        "provider": "here",
        "label": route_label,
        "points": points,
        "distance_miles": total_meters / METERS_PER_MILE,
        "duration_seconds": total_seconds,
        "time_anchors": _extract_here_spans_anchors(sections),
        "is_verified_truck_route": len(issues) == 0,
        "section_issues": issues,
    }


def fetch_here_truck_routes(
    origin: dict,
    destination: dict,
    departure_time: datetime,
    http_client: httpx.Client | None = None,
) -> dict:
    """
    Fallback truck routing via HERE Routing API v8 (`transportMode=truck`, `alternatives=2`).
    """
    api_key = getattr(settings, "HERE_API_KEY", "")
    if not api_key:
        raise ProviderConfigError(
            provider="here",
            message=(
                "HERE_API_KEY is not configured in backend/.env. "
                "Add a HERE Platform API key to enable truck-routing fallback."
            ),
        )

    dep_utc = (
        departure_time.replace(tzinfo=timezone.utc)
        if departure_time.tzinfo is None
        else departure_time.astimezone(timezone.utc)
    )
    departure_iso = dep_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    params = {
        "origin": f"{origin['lat']},{origin['lng']}",
        "destination": f"{destination['lat']},{destination['lng']}",
        "transportMode": "truck",
        "alternatives": 2,
        "departureTime": departure_iso,
        "return": "polyline,summary,spans,routeLabels",
        "spans": "length,duration",
        "apiKey": api_key,
    }

    try:
        if http_client is not None:
            response = http_client.get(HERE_ROUTING_URL, params=params, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as client:
                response = client.get(HERE_ROUTING_URL, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        logger.warning("HERE routing request timed out.")
        raise ProviderTimeoutError(
            provider="here",
            message="HERE routing request timed out.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code
        detail = ""
        try:
            detail = str(exc.response.json().get("title") or "")
        except ValueError:
            pass
        logger.warning("HERE routing HTTP %s: %s", status_code, detail or "no detail")
        if status_code in (401, 403):
            raise ProviderUpstreamError(
                provider="here",
                message="HERE routing authentication failed. Check HERE_API_KEY in backend/.env.",
                error_code="HERE_AUTH_ERROR",
            ) from exc
        if status_code in (400, 422) and "route" in detail.lower():
            raise RouteNotFoundError(
                provider="here",
                message=(
                    "No valid truck route could be found between these locations. "
                    "They may not be connected by a routable road network or may be "
                    "outside supported routing coverage."
                ),
                error_code="NO_ROUTE_FOUND",
            ) from exc
        raise ProviderUpstreamError(
            provider="here",
            message=f"HERE routing service failed (HTTP {status_code}).",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("HERE routing returned an invalid response: %s", type(exc).__name__)
        raise ProviderUpstreamError(
            provider="here",
            message="HERE routing returned an invalid response.",
        ) from exc

    verified_routes: list[dict] = []
    rejected_reasons: list[str] = []

    for idx, raw_route in enumerate(payload.get("routes", []), start=1):
        parsed = _parse_here_route(raw_route, idx)
        if parsed is None:
            rejected_reasons.append(f"HERE route {idx} had incomplete geometry or summary.")
            continue

        if parsed["is_verified_truck_route"]:
            verified_routes.append(parsed)
        else:
            rejected_reasons.append(
                f"HERE route {idx} excluded due to truck restrictions: "
                + "; ".join(parsed["section_issues"])
            )

    return {
        "provider": "here",
        "verified_routes": verified_routes,
        "rejected_reasons": rejected_reasons,
    }
