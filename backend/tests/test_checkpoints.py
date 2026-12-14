"""Unit tests for checkpoint generation, Haversine distance, and piecewise ETA."""

from datetime import datetime, timedelta, timezone

import pytest

from apps.routing.services.checkpoints import (
    assign_segment_miles,
    generate_checkpoints,
    haversine_miles,
    interpolate_elapsed_seconds,
)


def test_haversine_miles_same_point_and_one_degree_latitude() -> None:
    assert haversine_miles(41.8781, -87.6298, 41.8781, -87.6298) == 0.0

    # 1 degree of latitude on a sphere of radius 3958.7613 mi is ~69.09 miles.
    miles = haversine_miles(40.0, -90.0, 41.0, -90.0)
    assert miles == pytest.approx(69.0934, abs=0.05)


@pytest.mark.parametrize("interval_miles", [10, 25, 50])
def test_generate_checkpoints_respects_allowed_intervals_and_mile_sum(
    interval_miles: int,
) -> None:
    # Straight north-south line (~138.19 miles total).
    points = [(40.0, -90.0), (41.0, -90.0), (42.0, -90.0)]
    departure = datetime(2026, 12, 14, 8, 0, 0, tzinfo=timezone.utc)

    checkpoints = generate_checkpoints(
        points=points,
        departure_time=departure,
        total_duration_seconds=7200,
        interval_miles=interval_miles,
        total_distance_miles=138.0,
    )

    assert checkpoints[0]["mile_marker"] == 0.0
    assert checkpoints[0]["eta"] == departure
    assert checkpoints[-1]["mile_marker"] == 138.0
    assert checkpoints[-1]["eta"] == departure + timedelta(seconds=7200)

    # Intermediate checkpoints must step by exact interval_miles.
    expected_interior = list(range(interval_miles, 138, interval_miles))
    actual_interior = [cp["mile_marker"] for cp in checkpoints[1:-1]]
    assert actual_interior == expected_interior

    # Voronoi segment miles must sum cleanly to total route distance.
    total_attributed = sum(cp["segment_miles"] for cp in checkpoints)
    assert total_attributed == pytest.approx(138.0, abs=0.01)


def test_generate_checkpoints_rejects_unsupported_interval() -> None:
    with pytest.raises(ValueError, match="interval_miles"):
        generate_checkpoints(
            points=[(40.0, -90.0), (41.0, -90.0)],
            departure_time=datetime(2026, 12, 14, 8, 0, 0, tzinfo=timezone.utc),
            total_duration_seconds=3600,
            interval_miles=15,
        )


def test_piecewise_eta_interpolation_preserves_slow_and_fast_segments() -> None:
    # First 10 miles take 1800s (20 mph urban); next 50 miles take 3000s (60 mph interstate).
    anchors = [(0.0, 0.0), (10.0, 1800.0), (60.0, 4800.0)]

    assert interpolate_elapsed_seconds(5.0, 60.0, 4800.0, anchors) == pytest.approx(900.0)
    assert interpolate_elapsed_seconds(10.0, 60.0, 4800.0, anchors) == pytest.approx(1800.0)
    assert interpolate_elapsed_seconds(35.0, 60.0, 4800.0, anchors) == pytest.approx(3300.0)
    assert interpolate_elapsed_seconds(60.0, 60.0, 4800.0, anchors) == pytest.approx(4800.0)


def test_proportional_eta_fallback_without_anchors() -> None:
    elapsed = interpolate_elapsed_seconds(
        target_mile=25.0,
        total_miles=100.0,
        total_duration_seconds=7200.0,
        time_anchors=None,
    )
    assert elapsed == pytest.approx(1800.0)


def test_assign_segment_miles_voronoi_midpoints_exact_values() -> None:
    segments = assign_segment_miles([0.0, 25.0, 50.0, 60.0], total_miles=60.0)
    assert segments == pytest.approx([12.5, 25.0, 17.5, 5.0])
    assert sum(segments) == pytest.approx(60.0)


def test_generate_checkpoints_normalizes_naive_departure_to_utc() -> None:
    naive_dep = datetime(2026, 12, 14, 12, 0, 0)
    checkpoints = generate_checkpoints(
        points=[(40.0, -90.0), (40.5, -90.0)],
        departure_time=naive_dep,
        total_duration_seconds=1800,
        interval_miles=25,
    )
    assert checkpoints[0]["eta"].tzinfo == timezone.utc
    assert checkpoints[-1]["eta"] == datetime(2026, 12, 14, 12, 30, 0, tzinfo=timezone.utc)


def test_generate_checkpoints_aligns_geometry_distance_with_provider_road_distance() -> None:
    # Haversine straight-line distance from (40.0, -90.0) -> (42.0, -90.0) is ~138.19 miles,
    # whereas road curvature makes the provider's authoritative route distance 145.0 miles.
    points = [(40.0, -90.0), (41.0, -90.0), (42.0, -90.0)]
    departure = datetime(2026, 12, 14, 8, 0, 0, tzinfo=timezone.utc)
    # Road-mile maneuver anchors: first 25 miles take 2500s, remaining 120 miles take 7200s.
    anchors = [(0.0, 0.0), (25.0, 2500.0), (145.0, 9700.0)]

    checkpoints = generate_checkpoints(
        points=points,
        departure_time=departure,
        total_duration_seconds=9700,
        interval_miles=25,
        time_anchors=anchors,
        total_distance_miles=145.0,
    )

    # Exact spacing and authoritative destination mile marker.
    assert [cp["mile_marker"] for cp in checkpoints] == [
        0.0,
        25.0,
        50.0,
        75.0,
        100.0,
        125.0,
        145.0,
    ]
    # Origin and destination coordinates match exact endpoints despite ~138.19 vs 145.0 diff.
    assert (checkpoints[0]["lat"], checkpoints[0]["lng"]) == (40.0, -90.0)
    assert (checkpoints[-1]["lat"], checkpoints[-1]["lng"]) == (42.0, -90.0)

    # Sum of Voronoi segment miles equals authoritative route distance.
    assert sum(cp["segment_miles"] for cp in checkpoints) == pytest.approx(145.0, abs=0.01)

    # ETA interpolation stays consistent with road-mile anchors.
    assert checkpoints[1]["elapsed_seconds"] == pytest.approx(2500.0)
    assert checkpoints[1]["eta"] == departure + timedelta(seconds=2500)
    # At mile 85? Here mile 75 is halfway between 25 (2500s) and 145 (9700s): 50/120 * 7200 = 3000s -> 5500s.
    assert checkpoints[3]["elapsed_seconds"] == pytest.approx(5500.0)
    assert checkpoints[-1]["elapsed_seconds"] == pytest.approx(9700.0)
    assert checkpoints[-1]["eta"] == departure + timedelta(seconds=9700)
