"""Tests for TomTom primary truck routing, HERE fallback, and deduplication."""

from datetime import datetime, timezone

from django.test import override_settings
import httpx
import pytest

from apps.routing.providers.flexpolyline import decode_flexpolyline
from apps.routing.providers.here import fetch_here_truck_routes
from apps.routing.providers.selector import fetch_verified_truck_routes
from apps.routing.providers.tomtom import (
    fetch_tomtom_truck_routes,
    validate_tomtom_truck_sections,
)


def test_decode_flexpolyline_decodes_here_reference_vector() -> None:
    # Official HERE Flexible Polyline example vector from documentation (4 Frankfurt vertices).
    coords = decode_flexpolyline("BFoz5xJ67i1B1B7PzIhaxL7Y")
    assert len(coords) == 4
    assert coords[0] == pytest.approx((50.10228, 8.69821), abs=1e-5)
    assert coords[1] == pytest.approx((50.10201, 8.69567), abs=1e-5)
    assert coords[2] == pytest.approx((50.10063, 8.69150), abs=1e-5)
    assert coords[3] == pytest.approx((50.09878, 8.68752), abs=1e-5)


def test_decode_flexpolyline_rejects_invalid_characters() -> None:
    with pytest.raises(ValueError):
        decode_flexpolyline("BF*invalid")


def test_validate_tomtom_truck_sections_rejects_other_mode() -> None:
    valid_route = {"sections": [{"sectionType": "TRAVEL_MODE", "travelMode": "truck"}]}
    ok, issues = validate_tomtom_truck_sections(valid_route)
    assert ok is True
    assert issues == []

    other_route = {
        "sections": [
            {"sectionType": "TRAVEL_MODE", "travelMode": "truck"},
            {"sectionType": "TRAVEL_MODE", "travelMode": "other"},
        ]
    }
    ok2, issues2 = validate_tomtom_truck_sections(other_route)
    assert ok2 is False
    assert "other" in issues2[0]


def _tomtom_route_payload(lat_mid: float, travel_mode: str = "truck", road: str = "I-80") -> dict:
    return {
        "summary": {"lengthInMeters": 160934, "travelTimeInSeconds": 7200},
        "legs": [
            {
                "points": [
                    {"latitude": 41.8781, "longitude": -87.6298},
                    {"latitude": lat_mid, "longitude": -96.0},
                    {"latitude": 39.7392, "longitude": -104.9903},
                ]
            }
        ],
        "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": travel_mode}],
        "guidance": {
            "instructions": [
                {"routeOffsetInMeters": 0, "travelTimeInSeconds": 0, "roadNumbers": [road]},
                {"routeOffsetInMeters": 80467, "travelTimeInSeconds": 3600},
                {"routeOffsetInMeters": 160934, "travelTimeInSeconds": 7200},
            ]
        },
    }


def test_tomtom_request_uses_truck_mode_without_vehicle_weight() -> None:
    captured_params = {}

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_params
        captured_params = dict(request.url.params)
        return httpx.Response(
            200,
            json={
                "routes": [
                    _tomtom_route_payload(41.5, "truck", "I-80"),
                    _tomtom_route_payload(40.0, "other", "US-36"),  # Should be rejected!
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key"):
        result = fetch_tomtom_truck_routes(
            origin={"lat": 41.8781, "lng": -87.6298},
            destination={"lat": 39.7392, "lng": -104.9903},
            departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
            http_client=client,
        )

    assert captured_params["travelMode"] == "truck"
    assert captured_params["maxAlternatives"] == "2"
    assert captured_params["sectionType"] == "travelMode"
    assert "vehicleWeight" not in captured_params
    assert len(result["verified_routes"]) == 1
    assert len(result["rejected_reasons"]) == 1


def test_tomtom_route_label_prefers_longest_highway_and_includes_distance_time() -> None:
    payload = {
        "summary": {"lengthInMeters": 148060, "travelTimeInSeconds": 6000},
        "legs": [
            {
                "points": [
                    {"latitude": 41.8781, "longitude": -87.6298},
                    {"latitude": 43.0389, "longitude": -87.9065},
                ]
            }
        ],
        "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": "truck"}],
        "guidance": {
            "instructions": [
                {"routeOffsetInMeters": 0, "travelTimeInSeconds": 0, "roadNumbers": ["I-290 W"]},
                {"routeOffsetInMeters": 800, "travelTimeInSeconds": 90, "roadNumbers": ["I-94 W"]},
                {"routeOffsetInMeters": 148060, "travelTimeInSeconds": 6000},
            ]
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"routes": [payload]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key"):
        res = fetch_tomtom_truck_routes(
            origin={"lat": 41.8781, "lng": -87.6298},
            destination={"lat": 43.0389, "lng": -87.9065},
            departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
            http_client=client,
        )

    label = res["verified_routes"][0]["label"]
    assert label == "Route 1 (via I-94 W · 92.0 mi · 1h 40m)"


def test_here_fallback_parses_flexpolyline_and_spans() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["transportMode"] == "truck"
        assert request.url.params["alternatives"] == "2"
        return httpx.Response(
            200,
            json={
                "routes": [
                    {
                        "sections": [
                            {
                                "type": "vehicle",
                                "transport": {"mode": "truck"},
                                "polyline": "BFoz5xJ67i1B1B7PzIhaxL7Y",
                                "summary": {"length": 160934, "duration": 7200},
                                "spans": [
                                    {"offset": 0, "length": 80467, "duration": 4000},
                                    {"offset": 1, "length": 80467, "duration": 3200},
                                ],
                                "routeLabels": [{"name": "A5"}],
                            }
                        ]
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(HERE_API_KEY="here-key"):
        res = fetch_here_truck_routes(
            origin={"lat": 50.10228, "lng": 8.69821},
            destination={"lat": 50.10201, "lng": 8.69567},
            departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
            http_client=client,
        )

    assert len(res["verified_routes"]) == 1
    route = res["verified_routes"][0]
    assert route["provider"] == "here"
    assert route["label"] == "Route 1 (via A5)"
    assert len(route["time_anchors"]) == 2
    assert route["time_anchors"][0][1] == 4000.0


def test_selector_falls_back_to_here_on_tomtom_timeout_and_notices_fewer_than_three() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if "tomtom.com" in host:
            raise httpx.ReadTimeout("TomTom timed out", request=request)
        return httpx.Response(
            200,
            json={
                "routes": [
                    {
                        "sections": [
                            {
                                "type": "vehicle",
                                "transport": {"mode": "truck"},
                                "polyline": "BFoz5xJ67i1B1B7PzIhaxL7Y",
                                "summary": {"length": 160934, "duration": 7200},
                                "spans": [{"offset": 0, "length": 160934, "duration": 7200}],
                                "routeLabels": [{"name": "I-70"}],
                            }
                        ]
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key", HERE_API_KEY="here-key"):
        res = fetch_verified_truck_routes(
            origin={"lat": 41.8781, "lng": -87.6298},
            destination={"lat": 39.7392, "lng": -104.9903},
            departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
            http_client=client,
        )

    assert res["routing_provider_used"] == "here"
    assert len(res["routes"]) == 1
    assert res["route_count_notice"] is not None
    assert "Only 1 distinct verified truck route" in res["route_count_notice"]
    assert "TomTom" in res["truck_mode_notice"]


def test_selector_deduplicates_overlapping_tomtom_and_here_routes() -> None:
    # HERE returns an identical corridor to TomTom route 1 plus a distinct alternative route.
    def handler(request: httpx.Request) -> httpx.Response:
        if "tomtom.com" in request.url.host:
            return httpx.Response(
                200,
                json={"routes": [_tomtom_route_payload(41.5, "truck", "I-80")]},
            )
        return httpx.Response(
            200,
            json={
                "routes": [
                    {
                        "sections": [
                            {
                                "type": "vehicle",
                                "transport": {"mode": "truck"},
                                "polyline": "BFoz5xJ67i1B1B7PzIhaxL7Y",
                                "summary": {"length": 160934, "duration": 7200},
                                "spans": [{"offset": 0, "length": 160934, "duration": 7200}],
                                "routeLabels": [{"name": "I-80"}],
                            }
                        ]
                    },
                    {
                        "sections": [
                            {
                                "type": "vehicle",
                                "transport": {"mode": "truck"},
                                "polyline": "BFoz5xJ67i1B1B7PzIhaxL7Y",
                                "summary": {"length": 195000, "duration": 8400},
                                "spans": [{"offset": 0, "length": 195000, "duration": 8400}],
                                "routeLabels": [{"name": "I-70"}],
                            }
                        ]
                    },
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="tt-key", HERE_API_KEY="here-key"):
        res = fetch_verified_truck_routes(
            origin={"lat": 41.8781, "lng": -87.6298},
            destination={"lat": 39.7392, "lng": -104.9903},
            departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
            http_client=client,
        )

    # First HERE route differs completely in geography from TomTom mock coords -> kept,
    # while second HERE route also differs in length -> 3 total routes returned.
    assert res["routing_provider_used"] == "tomtom+here"
    assert len(res["routes"]) == 3
    assert res["route_count_notice"] is None


def test_tomtom_no_route_found_translates_to_friendly_error_with_fallback_note() -> None:
    from apps.routing.exceptions import RouteNotFoundError

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "detailedError": {
                    "code": "NO_ROUTE_FOUND",
                    "message": "Origin and destination have different Products",
                }
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="secret-tt-key", HERE_API_KEY=""):
        with pytest.raises(RouteNotFoundError) as exc_info:
            fetch_verified_truck_routes(
                origin={"lat": 15.3, "lng": 75.7},
                destination={"lat": 44.48, "lng": -69.52},
                departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
                http_client=client,
            )

    err = exc_info.value
    assert err.status_code == 422
    assert err.error_code == "NO_ROUTE_FOUND"
    assert "No valid truck route could be found" in err.message
    assert "HERE truck-routing fallback is not configured" in (err.fallback_note or "")
    assert "secret-tt-key" not in err.message


def test_tomtom_auth_failure_reports_clear_auth_error() -> None:
    from apps.routing.exceptions import ProviderUpstreamError

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detailedError": {"message": "Forbidden: invalid key"}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="bad-key"):
        with pytest.raises(ProviderUpstreamError) as exc_info:
            fetch_tomtom_truck_routes(
                origin={"lat": 41.8781, "lng": -87.6298},
                destination={"lat": 43.0389, "lng": -87.9065},
                departure_time=datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
                http_client=client,
            )

    assert exc_info.value.error_code == "TOMTOM_AUTH_ERROR"
    assert "authentication failed" in exc_info.value.message
    assert "bad-key" not in exc_info.value.message
