"""End-to-end integration tests for POST /api/routes/analyze/ with mocked providers."""

from datetime import datetime, timedelta, timezone

from django.test import override_settings
import httpx
import pytest
from rest_framework.test import APIClient

from apps.routing.services.analyzer import analyze_trip


def _build_hourly_block(
    start_utc: datetime,
    hours_count: int,
    *,
    wind: float = 15.0,
    rain: float = 0.0,
    showers: float = 0.0,
    snow: float = 0.0,
) -> dict:
    times = [
        (start_utc + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M")
        for h in range(hours_count)
    ]
    return {
        "hourly_units": {
            "wind_speed_10m": "mph",
            "wind_gusts_10m": "mph",
            "rain": "inch",
            "showers": "inch",
            "snowfall": "inch",
        },
        "hourly": {
            "time": times,
            "wind_speed_10m": [wind] * hours_count,
            "wind_gusts_10m": [wind + 5.0] * hours_count,
            "rain": [rain] * hours_count,
            "showers": [showers] * hours_count,
            "snowfall": [snow] * hours_count,
            "weather_code": [3] * hours_count,
        },
    }


def test_analyze_trip_end_to_end_selects_safest_route_and_builds_heatmap() -> None:
    dep = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)

    def handler(request: httpx.Request) -> httpx.Response:
        if "tomtom.com" in request.url.host:
            return httpx.Response(
                200,
                json={
                    "routes": [
                        # Route 1: faster, northern corridor through 42.5° -> hits 58 mph No Travel wind!
                        {
                            "summary": {"lengthInMeters": 80467, "travelTimeInSeconds": 3600},
                            "legs": [
                                {
                                    "points": [
                                        {"latitude": 41.0, "longitude": -88.0},
                                        {"latitude": 42.5, "longitude": -88.5},
                                        {"latitude": 41.0, "longitude": -89.0},
                                    ]
                                }
                            ],
                            "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": "truck"}],
                            "guidance": {"instructions": [{"roadNumbers": ["I-90"]}]},
                        },
                        # Route 2: slightly longer, southern corridor through 39.5° -> safe Low wind!
                        {
                            "summary": {"lengthInMeters": 96561, "travelTimeInSeconds": 4200},
                            "legs": [
                                {
                                    "points": [
                                        {"latitude": 41.0, "longitude": -88.0},
                                        {"latitude": 39.5, "longitude": -88.5},
                                        {"latitude": 41.0, "longitude": -89.0},
                                    ]
                                }
                            ],
                            "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": "truck"}],
                            "guidance": {"instructions": [{"roadNumbers": ["I-80"]}]},
                        },
                    ]
                },
            )

        # Open-Meteo response: northern latitudes (>= 41.8) get 58 mph wind, others get 12 mph.
        lats = [float(v) for v in request.url.params["latitude"].split(",")]
        payload = [
            _build_hourly_block(dep, 60, wind=58.0 if lat >= 41.8 else 12.0)
            for lat in lats
        ]
        return httpx.Response(200, json=payload if len(payload) > 1 else payload[0])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key", HERE_API_KEY=""):
        result = analyze_trip(
            origin={"label": "Origin", "lat": 41.0, "lng": -88.0},
            destination={"label": "Dest", "lat": 41.0, "lng": -89.0},
            departure_time=dep,
            load_weight_lbs=35000,
            checkpoint_interval_miles=25,
            http_client=client,
        )

    assert result["routing_provider_used"] == "tomtom"
    assert result["recommendation_status"] == "RECOMMENDED"
    assert result["recommended_route_id"] == "tomtom_route_2"
    assert result["has_no_safe_route"] is False
    assert result["has_insufficient_forecast_coverage"] is False
    assert result["route_count_notice"] is not None
    assert "Routing & Search © TomTom" in result["attributions"]
    assert "Weather data by Open-Meteo.com (CC BY 4.0)" in result["attributions"]

    # Ranked route #1 must be Route 2 (safe); Route 1 must be marked ineligible due to No Travel.
    assert result["routes"][0]["id"] == "tomtom_route_2"
    assert result["routes"][0]["is_recommended"] is True
    assert result["routes"][0]["is_safe_eligible"] is True
    assert result["routes"][1]["id"] == "tomtom_route_1"
    assert result["routes"][1]["is_safe_eligible"] is False
    assert result["routes"][1]["summary"]["no_travel_miles"] > 0

    # Heatmap covers hours 0..48.
    assert result["heatmap"]["hours"] == list(range(49))
    assert len(result["heatmap"]["points"]) == len(result["heatmap"]["weights"])


def test_analyze_endpoint_validates_inputs_and_handles_missing_keys() -> None:
    api_client = APIClient()
    future_dep = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Invalid interval
    bad_interval = api_client.post(
        "/api/routes/analyze/",
        {
            "origin": {"lat": 41.8, "lng": -87.6},
            "destination": {"lat": 39.7, "lng": -104.9},
            "departure_time": future_dep,
            "load_weight_lbs": 40000,
            "checkpoint_interval_miles": 15,
        },
        format="json",
    )
    assert bad_interval.status_code == 400

    # Identical origin and destination
    same_points = api_client.post(
        "/api/routes/analyze/",
        {
            "origin": {"lat": 41.8, "lng": -87.6},
            "destination": {"lat": 41.8, "lng": -87.6},
            "departure_time": future_dep,
            "load_weight_lbs": 40000,
            "checkpoint_interval_miles": 25,
        },
        format="json",
    )
    assert same_points.status_code == 400


def test_analyze_endpoint_returns_complete_response_when_mocked(monkeypatch) -> None:
    dep_dt = datetime.now(timezone.utc) + timedelta(hours=2)
    dep_iso = dep_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    monkeypatch.setattr(
        "apps.routing.views.analyze_trip",
        lambda **kwargs: {
            "inputs": {"departure_time": dep_iso},
            "recommendation_status": "RECOMMENDED",
            "recommended_route_id": "tomtom_route_1",
            "routes": [],
            "heatmap": {"hours": list(range(49)), "points": [], "weights": []},
        },
    )

    api_client = APIClient()
    resp = api_client.post(
        "/api/routes/analyze/",
        {
            "origin": {"label": "Chicago, IL", "lat": 41.8781, "lng": -87.6298},
            "destination": {"label": "Denver, CO", "lat": 39.7392, "lng": -104.9903},
            "departure_time": dep_iso,
            "load_weight_lbs": 42000,
            "checkpoint_interval_miles": 25,
        },
        format="json",
    )
    assert resp.status_code == 200
    assert resp.json()["recommended_route_id"] == "tomtom_route_1"


def test_analyze_trip_marks_missing_showers_as_unknown_and_withholds_recommendation() -> None:
    dep = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)

    def handler(request: httpx.Request) -> httpx.Response:
        if "tomtom.com" in request.url.host:
            return httpx.Response(
                200,
                json={
                    "routes": [
                        {
                            "summary": {"lengthInMeters": 80467, "travelTimeInSeconds": 3600},
                            "legs": [
                                {
                                    "points": [
                                        {"latitude": 41.0, "longitude": -88.0},
                                        {"latitude": 41.0, "longitude": -89.0},
                                    ]
                                }
                            ],
                            "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": "truck"}],
                        }
                    ]
                },
            )

        lats = request.url.params["latitude"].split(",")
        block = _build_hourly_block(dep, 60, wind=10.0)
        block["hourly"]["showers"] = [None] * 60
        payload = [block for _ in lats]
        return httpx.Response(200, json=payload if len(payload) > 1 else payload[0])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key", HERE_API_KEY=""):
        result = analyze_trip(
            origin={"label": "Origin", "lat": 41.0, "lng": -88.0},
            destination={"label": "Dest", "lat": 41.0, "lng": -89.0},
            departure_time=dep,
            load_weight_lbs=20000,
            checkpoint_interval_miles=25,
            http_client=client,
        )

    assert result["recommendation_status"] == "INSUFFICIENT_FORECAST_COVERAGE"
    assert result["recommended_route_id"] is None
    assert result["has_insufficient_forecast_coverage"] is True
    assert result["routes"][0]["summary"]["unknown_miles"] > 0
    assert result["routes"][0]["summary"]["no_travel_miles"] == 0.0


def test_analyze_trip_handles_open_meteo_429_by_marking_unknown_and_withholding_recommendation() -> None:
    dep = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)

    def handler(request: httpx.Request) -> httpx.Response:
        if "tomtom.com" in request.url.host:
            return httpx.Response(
                200,
                json={
                    "routes": [
                        {
                            "summary": {"lengthInMeters": 80467, "travelTimeInSeconds": 3600},
                            "legs": [
                                {
                                    "points": [
                                        {"latitude": 41.0, "longitude": -88.0},
                                        {"latitude": 41.0, "longitude": -89.0},
                                    ]
                                }
                            ],
                            "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": "truck"}],
                        }
                    ]
                },
            )
        return httpx.Response(429, headers={"Retry-After": "60"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key", HERE_API_KEY=""):
        result = analyze_trip(
            origin={"label": "Origin", "lat": 41.0, "lng": -88.0},
            destination={"label": "Dest", "lat": 41.0, "lng": -89.0},
            departure_time=dep,
            load_weight_lbs=40000,
            checkpoint_interval_miles=25,
            http_client=client,
        )

    assert result["recommendation_status"] == "INSUFFICIENT_FORECAST_COVERAGE"
    assert result["recommended_route_id"] is None
    assert result["has_insufficient_forecast_coverage"] is True
    assert result["routes"][0]["is_safe_eligible"] is False
    assert result["routes"][0]["summary"]["unknown_miles"] > 0
    assert "rate limit" in (result.get("weather_notice") or "").lower()
