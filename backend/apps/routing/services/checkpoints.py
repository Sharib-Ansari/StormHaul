"""
Checkpoint generation, Haversine distance calculation, and piecewise ETA interpolation.

Coordinates throughout this module use (latitude, longitude) tuples in decimal degrees.
"""

from bisect import bisect_right
from datetime import datetime, timedelta, timezone
import math

EARTH_RADIUS_MILES = 3958.7613
ALLOWED_CHECKPOINT_INTERVALS = (10, 25, 50)


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate the great-circle surface distance between two GPS points in statute miles.

    Uses the Haversine formula because Earth is curved, so degree differences do not
    translate linearly to miles across different latitudes.
    """
    if lat1 == lat2 and lng1 == lng2:
        return 0.0

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)

    sin_half_phi = math.sin(delta_phi / 2.0)
    sin_half_lambda = math.sin(delta_lambda / 2.0)

    a = (
        sin_half_phi * sin_half_phi
        + math.cos(phi1) * math.cos(phi2) * sin_half_lambda * sin_half_lambda
    )
    # Clamp to [0, 1] to prevent floating-point rounding above 1.0 on antipodal points.
    a = min(1.0, max(0.0, a))
    central_angle = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * central_angle


def build_cumulative_distances(points: list[tuple[float, float]]) -> list[float]:
    """
    Compute cumulative Haversine miles from the start of a polyline to each vertex.
    """
    if not points:
        raise ValueError("Route polyline must contain at least one coordinate.")

    cumulative = [0.0]
    running_total = 0.0
    for idx in range(1, len(points)):
        prev_lat, prev_lng = points[idx - 1]
        curr_lat, curr_lng = points[idx]
        running_total += haversine_miles(prev_lat, prev_lng, curr_lat, curr_lng)
        cumulative.append(running_total)
    return cumulative


def interpolate_point_at_distance(
    points: list[tuple[float, float]],
    cumulative_miles: list[float],
    target_mile: float,
) -> tuple[float, float]:
    """
    Find the (lat, lng) coordinate at a given mile marker along a polyline.
    """
    if len(points) != len(cumulative_miles):
        raise ValueError("points and cumulative_miles must have the same length.")
    if len(points) == 1 or target_mile <= 0.0:
        return points[0]

    total_miles = cumulative_miles[-1]
    if total_miles <= 0.0 or target_mile >= total_miles:
        return points[-1]

    # Locate the segment [seg_idx - 1, seg_idx] containing target_mile.
    seg_idx = bisect_right(cumulative_miles, target_mile)
    seg_idx = min(max(seg_idx, 1), len(points) - 1)

    start_mile = cumulative_miles[seg_idx - 1]
    end_mile = cumulative_miles[seg_idx]
    segment_length = end_mile - start_mile

    if segment_length <= 0.0:
        return points[seg_idx]

    fraction = (target_mile - start_mile) / segment_length
    lat1, lng1 = points[seg_idx - 1]
    lat2, lng2 = points[seg_idx]

    interp_lat = lat1 + (lat2 - lat1) * fraction
    interp_lng = lng1 + (lng2 - lng1) * fraction
    return (interp_lat, interp_lng)


def _normalize_time_anchors(
    time_anchors: list[tuple[float, float]],
    total_miles: float,
    total_duration_seconds: float,
) -> list[tuple[float, float]]:
    """
    Sanitize optional (distance_miles, elapsed_seconds) anchors so they form a valid,
    non-decreasing curve spanning from (0, 0) to (total_miles, total_duration_seconds).
    """
    cleaned: list[tuple[float, float]] = [(0.0, 0.0)]
    last_dist = 0.0
    last_time = 0.0

    for dist, elapsed in sorted(time_anchors, key=lambda item: item[0]):
        if dist <= 0.0 or dist >= total_miles:
            continue
        # Enforce monotonicity against floating-point or provider jitter.
        if dist >= last_dist and total_duration_seconds >= elapsed >= last_time:
            cleaned.append((float(dist), float(elapsed)))
            last_dist = float(dist)
            last_time = float(elapsed)

    if total_miles > last_dist or total_duration_seconds > last_time:
        cleaned.append((float(total_miles), float(total_duration_seconds)))
    return cleaned


def interpolate_elapsed_seconds(
    target_mile: float,
    total_miles: float,
    total_duration_seconds: float,
    time_anchors: list[tuple[float, float]] | None = None,
) -> float:
    """
    Estimate elapsed travel time (in seconds) at target_mile.

    Uses piecewise linear interpolation across provider maneuver anchors when
    available so slower urban segments and faster highway stretches are preserved.
    Falls back to proportional interpolation when no intermediate anchors exist.
    """
    if total_miles <= 0.0 or target_mile <= 0.0 or total_duration_seconds <= 0.0:
        return 0.0
    if target_mile >= total_miles:
        return float(total_duration_seconds)

    if not time_anchors:
        return float(total_duration_seconds) * (target_mile / total_miles)

    anchors = _normalize_time_anchors(
        time_anchors=time_anchors,
        total_miles=total_miles,
        total_duration_seconds=total_duration_seconds,
    )
    anchor_distances = [item[0] for item in anchors]

    idx = bisect_right(anchor_distances, target_mile)
    idx = min(max(idx, 1), len(anchors) - 1)

    d0, t0 = anchors[idx - 1]
    d1, t1 = anchors[idx]
    span = d1 - d0
    if span <= 0.0:
        return t1

    fraction = (target_mile - d0) / span
    return t0 + (t1 - t0) * fraction


def assign_segment_miles(mile_markers: list[float], total_miles: float) -> list[float]:
    """
    Attribute representative road miles to each checkpoint using Voronoi midpoints.

    Because adjacent midpoints telescope cleanly from 0 to total_miles, summing
    segment_miles across all checkpoints always equals total_miles.
    """
    count = len(mile_markers)
    if count == 0:
        return []
    if count == 1:
        return [round(float(total_miles), 4)]

    segments: list[float] = []
    for idx in range(count):
        left_bound = (
            0.0
            if idx == 0
            else (mile_markers[idx - 1] + mile_markers[idx]) / 2.0
        )
        right_bound = (
            float(total_miles)
            if idx == count - 1
            else (mile_markers[idx] + mile_markers[idx + 1]) / 2.0
        )
        segments.append(max(0.0, right_bound - left_bound))
    return segments


def _build_mile_markers(total_miles: float, interval_miles: int) -> list[float]:
    """Build [0.0, interval, 2*interval, ..., total_miles] without near-duplicate ends."""
    if total_miles <= 0.0:
        return [0.0]

    markers = [0.0]
    current = float(interval_miles)
    # Avoid placing a checkpoint practically on top of the destination (< 1e-6 mi away).
    while current < total_miles - 1e-6:
        markers.append(current)
        current += float(interval_miles)
    markers.append(float(total_miles))
    return markers


def generate_checkpoints(
    points: list[tuple[float, float]],
    departure_time: datetime,
    total_duration_seconds: float,
    interval_miles: int,
    time_anchors: list[tuple[float, float]] | None = None,
    total_distance_miles: float | None = None,
) -> list[dict]:
    """
    Sample a route polyline at every 10, 25, or 50 miles and compute each checkpoint's ETA.

    Distance alignment when the routing provider supplies `total_distance_miles`:
    - Polyline vertices connected by straight Haversine segments slightly
      underestimate true curved road length (`geo_total_miles <= total_distance_miles`).
    - Mile markers (`0, interval, ..., route_total_miles`), Voronoi `segment_miles`,
      and maneuver `time_anchors` all remain in authoritative road miles.
    - When looking up each checkpoint's `(lat, lng)` on the polyline, we scale
      `geo_target = mile_marker * (geo_total_miles / route_total_miles)` so mile `0`
      maps to the exact origin and `route_total_miles` maps to the exact destination.
    """
    if interval_miles not in ALLOWED_CHECKPOINT_INTERVALS:
        raise ValueError(
            f"interval_miles must be one of {ALLOWED_CHECKPOINT_INTERVALS}, got {interval_miles}."
        )
    if total_duration_seconds < 0:
        raise ValueError("total_duration_seconds cannot be negative.")

    if departure_time.tzinfo is None:
        departure_utc = departure_time.replace(tzinfo=timezone.utc)
    else:
        departure_utc = departure_time.astimezone(timezone.utc)

    cumulative_geo_miles = build_cumulative_distances(points)
    geo_total_miles = cumulative_geo_miles[-1]

    route_total_miles = (
        float(total_distance_miles)
        if total_distance_miles is not None
        else geo_total_miles
    )
    if route_total_miles < 0:
        raise ValueError("total_distance_miles cannot be negative.")

    mile_markers = _build_mile_markers(route_total_miles, interval_miles)
    segment_miles_list = assign_segment_miles(mile_markers, route_total_miles)

    checkpoints: list[dict] = []
    for index, mile_marker in enumerate(mile_markers):
        if route_total_miles > 0.0:
            geo_target = mile_marker * (geo_total_miles / route_total_miles)
        else:
            geo_target = 0.0

        lat, lng = interpolate_point_at_distance(points, cumulative_geo_miles, geo_target)
        elapsed_seconds = interpolate_elapsed_seconds(
            target_mile=mile_marker,
            total_miles=route_total_miles,
            total_duration_seconds=total_duration_seconds,
            time_anchors=time_anchors,
        )
        eta = departure_utc + timedelta(seconds=elapsed_seconds)

        checkpoints.append(
            {
                "index": index,
                "mile_marker": round(mile_marker, 4),
                "segment_miles": round(segment_miles_list[index], 4),
                "lat": round(lat, 6),
                "lng": round(lng, 6),
                "elapsed_seconds": round(elapsed_seconds, 2),
                "eta": eta,
            }
        )

    return checkpoints
