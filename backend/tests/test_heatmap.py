"""Tests for the deduplicated corridor grid and 0-48h weather heatmap builder."""

from datetime import datetime, timedelta, timezone

import pytest

from apps.routing.services.heatmap import build_corridor_grid, build_heatmap_matrix


def test_build_corridor_grid_deduplicates_overlapping_routes() -> None:
    shared_corridor = [(41.8, -87.6), (41.5, -89.0), (41.6, -91.5), (41.2, -95.9)]
    routes = [
        {"points": shared_corridor},
        {"points": shared_corridor},  # Exact overlap should not duplicate grid cells.
    ]
    grid = build_corridor_grid(routes, max_points=100)
    assert len(grid) == 4


def test_build_heatmap_matrix_uses_approved_intensities_and_tracks_unknowns() -> None:
    dep = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)
    # Provide only 25 hours (0..24) so hours 25..48 are out of horizon -> None (Unknown).
    times = [dep + timedelta(hours=h) for h in range(25)]

    forecast = {
        "times": times,
        "wind_mph": [10.0 if h < 10 else (30.0 if h < 20 else 58.0) for h in range(25)],
        "wind_gusts_mph": [15.0] * 25,
        "rain_in_hr": [0.0] * 25,
        "showers_in_hr": [0.0] * 25,
        "snow_in_hr": [0.0] * 25,
        "weather_code": [3] * 25,
    }

    heatmap = build_heatmap_matrix(
        grid_points=[(41.8781, -87.6298)],
        location_forecasts=[forecast],
        departure_time=dep,
        load_weight_lbs=25000.0,
    )

    assert heatmap["hours"] == list(range(49))
    assert heatmap["points"] == [[-87.6298, 41.8781]]
    weights = heatmap["weights"][0]
    assert len(weights) == 49
    assert weights[0] == pytest.approx(0.00)    # Low
    assert weights[12] == pytest.approx(0.25)   # Moderate
    assert weights[22] == pytest.approx(1.00)   # No Travel
    assert weights[30] is None                  # Out of horizon -> Unknown (separate from 0.00)
    assert heatmap["out_of_horizon_hours"] == list(range(25, 49))
