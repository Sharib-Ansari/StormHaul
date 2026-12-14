"""Unit tests for weather thresholds, rain+showers, cargo weight rules, and risk summary."""

import pytest

from apps.routing.services.risk_engine import (
    HEATMAP_INTENSITY,
    calculate_liquid_rain_in_hr,
    classify_rain_risk,
    classify_snow_risk,
    classify_wind_risk,
    evaluate_checkpoint_risk,
    summarize_route_risk,
)


@pytest.mark.parametrize(
    ("rain", "showers", "expected"),
    [
        (0.0, 0.0, 0.0),
        (0.15, 0.12, 0.27),
        (0.20, 0.0, 0.20),      # Regional/CPM model where provider confirms showers == 0.0
        (0.0, 0.30, 0.30),      # Convective showers only with confirmed rain == 0.0
    ],
)
def test_calculate_liquid_rain_sums_rain_and_showers(
    rain: float, showers: float, expected: float
) -> None:
    assert calculate_liquid_rain_in_hr(rain, showers) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("rain", "showers"),
    [
        (0.15, None),
        (None, 0.15),
        (None, None),
    ],
)
def test_calculate_liquid_rain_rejects_missing_components(
    rain: float | None, showers: float | None
) -> None:
    with pytest.raises(ValueError, match="missing values"):
        calculate_liquid_rain_in_hr(rain, showers)


@pytest.mark.parametrize(
    ("wind_mph", "expected_level"),
    [
        (0.0, "Low"),
        (24.99, "Low"),
        (25.0, "Moderate"),
        (34.99, "Moderate"),
        (35.0, "High"),
        (44.99, "High"),
        (45.0, "Severe"),
        (54.99, "Severe"),
        (55.0, "No Travel"),
        (72.0, "No Travel"),
    ],
)
def test_wind_threshold_boundaries_with_light_load(
    wind_mph: float, expected_level: str
) -> None:
    level, load_applied = classify_wind_risk(wind_mph, load_weight_lbs=10000.0)
    assert level == expected_level
    assert load_applied is False


@pytest.mark.parametrize(
    ("wind_mph", "load_lbs", "expected_level", "expected_load_flag"),
    [
        # 35-44 mph + >40,000 lb -> Severe
        (35.0, 40000.0, "High", False),
        (35.0, 40001.0, "Severe", True),
        (44.99, 40001.0, "Severe", True),
        # 45-54 mph + >30,000 lb -> No Travel
        (45.0, 30000.0, "Severe", False),
        (45.0, 30001.0, "No Travel", True),
        (54.99, 30001.0, "No Travel", True),
        # >= 55 mph -> No Travel for ANY load
        (55.0, 0.0, "No Travel", False),
        (55.0, 45000.0, "No Travel", False),
    ],
)
def test_cargo_weight_boundary_rules(
    wind_mph: float,
    load_lbs: float,
    expected_level: str,
    expected_load_flag: bool,
) -> None:
    level, load_applied = classify_wind_risk(wind_mph, load_lbs)
    assert level == expected_level
    assert load_applied is expected_load_flag


@pytest.mark.parametrize(
    ("rain_in_hr", "expected_level"),
    [
        (0.0, "Low"),
        (0.099, "Low"),
        (0.10, "Moderate"),
        (0.249, "Moderate"),
        (0.25, "High"),
        (0.499, "High"),
        (0.50, "Severe"),
        (1.00, "Severe"),
        (1.001, "No Travel"),
    ],
)
def test_liquid_rain_threshold_boundaries(
    rain_in_hr: float, expected_level: str
) -> None:
    assert classify_rain_risk(rain_in_hr) == expected_level


@pytest.mark.parametrize(
    ("snow_in_hr", "expected_level"),
    [
        (0.0, "Low"),
        (0.49, "Low"),
        (0.5, "Moderate"),
        (0.99, "Moderate"),
        (1.0, "High"),
        (1.99, "High"),
        (2.0, "Severe"),
        (3.0, "Severe"),
        (3.01, "No Travel"),
    ],
)
def test_snow_threshold_boundaries(snow_in_hr: float, expected_level: str) -> None:
    assert classify_snow_risk(snow_in_hr) == expected_level


def test_evaluate_checkpoint_combines_rain_and_showers_and_keeps_snow_separate() -> None:
    weather = {
        "forecast_available": True,
        "wind_mph": 15.0,
        "rain_in_hr": 0.15,
        "showers_in_hr": 0.12,  # Combined liquid rain = 0.27 -> High
        "snow_in_hr": 0.4,      # Kept separate -> Low
    }
    risk = evaluate_checkpoint_risk(weather, load_weight_lbs=35000.0)
    assert risk["level"] == "High"
    assert risk["heatmap_intensity"] == HEATMAP_INTENSITY["High"] == 0.50
    assert risk["dominant_factor"] == "rain"
    assert risk["breakdown"]["liquid_rain_in_hr"] == pytest.approx(0.27)
    assert risk["breakdown"]["snow_level"] == "Low"


def test_evaluate_checkpoint_handles_unknown_and_missing_forecasts() -> None:
    out_of_horizon = evaluate_checkpoint_risk({"forecast_available": False}, 40000.0)
    assert out_of_horizon["level"] == "Unknown"
    assert out_of_horizon["score"] is None
    assert out_of_horizon["heatmap_intensity"] is None
    assert out_of_horizon["forecast_available"] is False

    # Missing rain or showers must classify as Unknown rather than treating None as 0.0.
    rain_only_missing_showers = evaluate_checkpoint_risk(
        {"wind_mph": 15.0, "rain_in_hr": 0.15, "showers_in_hr": None, "snow_in_hr": 0.0},
        40000.0,
    )
    assert rain_only_missing_showers["level"] == "Unknown"
    assert rain_only_missing_showers["forecast_available"] is False

    showers_only_missing_rain = evaluate_checkpoint_risk(
        {"wind_mph": 15.0, "rain_in_hr": None, "showers_in_hr": 0.15, "snow_in_hr": 0.0},
        40000.0,
    )
    assert showers_only_missing_rain["level"] == "Unknown"
    assert showers_only_missing_rain["forecast_available"] is False

    # Explicit 0.0 for both rain and showers must remain a valid Low measurement.
    explicit_zero_precip = evaluate_checkpoint_risk(
        {"wind_mph": 15.0, "rain_in_hr": 0.0, "showers_in_hr": 0.0, "snow_in_hr": 0.0},
        40000.0,
    )
    assert explicit_zero_precip["level"] == "Low"
    assert explicit_zero_precip["forecast_available"] is True
    assert explicit_zero_precip["breakdown"]["liquid_rain_in_hr"] == 0.0

    # Both rain and showers available -> summed accurately.
    both_available = evaluate_checkpoint_risk(
        {"wind_mph": 15.0, "rain_in_hr": 0.15, "showers_in_hr": 0.12, "snow_in_hr": 0.0},
        40000.0,
    )
    assert both_available["level"] == "High"
    assert both_available["breakdown"]["liquid_rain_in_hr"] == pytest.approx(0.27)


def test_summarize_route_risk_separates_no_travel_and_unknown_miles() -> None:
    checkpoints = [
        {"segment_miles": 25.0, "risk": evaluate_checkpoint_risk({"wind_mph": 10.0, "rain_in_hr": 0.0, "showers_in_hr": 0.0, "snow_in_hr": 0.0}, 20000)},
        {"segment_miles": 25.0, "risk": evaluate_checkpoint_risk({"wind_mph": 40.0, "rain_in_hr": 0.0, "showers_in_hr": 0.0, "snow_in_hr": 0.0}, 20000)},
        {"segment_miles": 25.0, "risk": evaluate_checkpoint_risk({"wind_mph": 60.0, "rain_in_hr": 0.0, "showers_in_hr": 0.0, "snow_in_hr": 0.0}, 20000)},
        {"segment_miles": 25.0, "risk": evaluate_checkpoint_risk({"forecast_available": False}, 20000)},
    ]

    summary = summarize_route_risk(checkpoints, total_distance_miles=100.0)
    assert summary["distance_miles"] == 100.0
    assert summary["low_miles"] == 25.0
    assert summary["high_miles"] == 25.0
    assert summary["no_travel_miles"] == 25.0
    assert summary["unknown_miles"] == 25.0
    assert summary["severe_miles"] == 0.0
    # Average risk over evaluated 75 miles: (0*25 + 2*25 + 4*25) / 75 = 2.0
    assert summary["average_risk_score"] == pytest.approx(2.0)
    assert summary["average_risk_label"] == "High"
