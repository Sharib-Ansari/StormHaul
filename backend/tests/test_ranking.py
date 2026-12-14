"""Unit tests for the No Travel / Unknown safety gates and 4-priority route ranking."""

from apps.routing.services.ranking import is_route_safe_eligible, rank_routes


def _make_route(
    route_id: str,
    *,
    severe: float = 0.0,
    high: float = 0.0,
    no_travel: float = 0.0,
    unknown: float = 0.0,
    avg_risk: float | None = 0.2,
    duration_seconds: int = 36000,
) -> dict:
    return {
        "id": route_id,
        "label": f"Route {route_id}",
        "summary": {
            "distance_miles": 500.0,
            "duration_seconds": duration_seconds,
            "severe_miles": severe,
            "high_miles": high,
            "no_travel_miles": no_travel,
            "unknown_miles": unknown,
            "average_risk_score": avg_risk,
        },
    }


def test_is_route_safe_eligible_requires_zero_no_travel_and_zero_unknown() -> None:
    assert is_route_safe_eligible({"no_travel_miles": 0.0, "unknown_miles": 0.0}) is True
    assert is_route_safe_eligible({"no_travel_miles": 5.0, "unknown_miles": 0.0}) is False
    assert is_route_safe_eligible({"no_travel_miles": 0.0, "unknown_miles": 5.0}) is False


def test_ranking_prioritizes_severe_then_high_then_avg_risk_then_duration() -> None:
    # Priority 1: Fewest Severe miles beats fewer High miles and faster duration.
    r1 = _make_route("A", severe=25.0, high=0.0, avg_risk=0.1, duration_seconds=20000)
    r2 = _make_route("B", severe=0.0, high=100.0, avg_risk=1.5, duration_seconds=30000)
    res = rank_routes([r1, r2])
    assert res["recommended_route_id"] == "B"

    # Priority 2: Equal Severe miles -> fewest High miles wins.
    r3 = _make_route("C", severe=10.0, high=50.0, avg_risk=0.5, duration_seconds=20000)
    r4 = _make_route("D", severe=10.0, high=25.0, avg_risk=0.9, duration_seconds=25000)
    res2 = rank_routes([r3, r4])
    assert res2["recommended_route_id"] == "D"

    # Priority 3: Equal Severe & High miles -> lowest avg risk wins.
    r5 = _make_route("E", severe=10.0, high=25.0, avg_risk=0.8, duration_seconds=20000)
    r6 = _make_route("F", severe=10.0, high=25.0, avg_risk=0.4, duration_seconds=25000)
    res3 = rank_routes([r5, r6])
    assert res3["recommended_route_id"] == "F"

    # Priority 4: Equal Severe, High, & avg risk -> shortest travel time wins.
    r7 = _make_route("G", severe=10.0, high=25.0, avg_risk=0.4, duration_seconds=26000)
    r8 = _make_route("H", severe=10.0, high=25.0, avg_risk=0.4, duration_seconds=22000)
    res4 = rank_routes([r7, r8])
    assert res4["recommended_route_id"] == "H"


def test_no_travel_and_unknown_routes_are_excluded_from_recommendation() -> None:
    unsafe_no_travel = _make_route("1", severe=0.0, no_travel=5.0, avg_risk=0.1)
    unsafe_unknown = _make_route("2", severe=0.0, unknown=10.0, avg_risk=0.0)
    safe_route = _make_route("3", severe=20.0, high=30.0, avg_risk=0.9)

    result = rank_routes([unsafe_no_travel, unsafe_unknown, safe_route])
    assert result["recommendation_status"] == "RECOMMENDED"
    assert result["recommended_route_id"] == "3"
    assert result["has_no_safe_route"] is False
    assert result["has_insufficient_forecast_coverage"] is False
    assert [r["id"] for r in result["routes"]] == ["3", "2", "1"]
    assert result["routes"][0]["is_recommended"] is True
    assert result["routes"][1]["is_safe_eligible"] is False
    assert result["routes"][2]["is_safe_eligible"] is False


def test_all_routes_with_no_travel_return_no_safe_route_warning() -> None:
    r1 = _make_route("1", no_travel=25.0)
    r2 = _make_route("2", no_travel=10.0)

    result = rank_routes([r1, r2])
    assert result["recommendation_status"] == "NO_SAFE_ROUTE"
    assert result["recommended_route_id"] is None
    assert result["has_no_safe_route"] is True
    assert result["has_insufficient_forecast_coverage"] is False
    assert all(r["is_recommended"] is False for r in result["routes"])
    # Informational ordering still puts fewer No Travel miles first.
    assert [r["id"] for r in result["routes"]] == ["2", "1"]


def test_all_routes_with_unknown_weather_return_insufficient_coverage_warning() -> None:
    r1 = _make_route("1", unknown=50.0, avg_risk=0.1)
    r2 = _make_route("2", unknown=25.0, avg_risk=0.2)

    result = rank_routes([r1, r2])
    assert result["recommendation_status"] == "INSUFFICIENT_FORECAST_COVERAGE"
    assert result["recommended_route_id"] is None
    assert result["has_no_safe_route"] is False
    assert result["has_insufficient_forecast_coverage"] is True
    assert all(r["is_recommended"] is False for r in result["routes"])
