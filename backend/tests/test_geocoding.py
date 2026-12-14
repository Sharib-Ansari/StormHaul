"""Unit and API tests for TomTom geocoding integration (mocked HTTP)."""

from django.core.cache import cache
from django.test import override_settings
import httpx
from rest_framework.test import APIClient

from apps.geocoding.client import geocode_search


def test_geocode_search_formats_and_caches_tomtom_results() -> None:
    cache.clear()
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        assert "api.tomtom.com/search/2/search/" in str(request.url)
        assert request.url.params["key"] == "fake-tomtom-key"
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "address": {"freeformAddress": "Chicago, IL, USA", "countryCode": "US"},
                        "position": {"lat": 41.8781, "lon": -87.6298},
                    },
                    {
                        "address": {"freeformAddress": "Chicago Heights, IL, USA", "countryCode": "US"},
                        "position": {"lat": 41.5061, "lon": -87.6356},
                    },
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="fake-tomtom-key"):
        first = geocode_search("Chicago", limit=5, http_client=client)
        second = geocode_search("chicago", limit=5, http_client=client)

    assert call_count == 1
    assert first == second
    assert first["attribution"] == "© TomTom"
    assert first["results"][0] == {
        "label": "Chicago, IL, USA",
        "lat": 41.8781,
        "lng": -87.6298,
        "country": "US",
    }


@override_settings(TOMTOM_API_KEY="")
def test_geocode_endpoint_returns_503_when_key_missing() -> None:
    cache.clear()
    api_client = APIClient()
    response = api_client.get("/api/geocode/?q=Chicago")

    assert response.status_code == 503
    assert "TOMTOM_API_KEY" in response.json()["detail"]


def test_geocode_endpoint_validates_query_and_limit() -> None:
    api_client = APIClient()
    assert api_client.get("/api/geocode/?q=a").status_code == 400
    assert api_client.get("/api/geocode/?q=Chicago&limit=99").status_code == 400


def test_geocode_search_disambiguates_ambiguous_us_state_and_country_labels() -> None:
    cache.clear()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "address": {
                            "freeformAddress": "China, ME",
                            "countrySubdivision": "ME",
                            "countrySubdivisionName": "Maine",
                            "country": "United States",
                            "countryCode": "US",
                        },
                        "position": {"lat": 44.4787, "lon": -69.517},
                    },
                    {
                        "address": {
                            "freeformAddress": "Bengaluru, Karnataka",
                            "country": "India",
                            "countryCode": "IN",
                        },
                        "position": {"lat": 12.9716, "lon": 77.5946},
                    },
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with override_settings(TOMTOM_API_KEY="fake-tomtom-key"):
        res = geocode_search("China", limit=5, http_client=client)

    assert res["results"][0]["label"] == "China, Maine, USA"
    assert res["results"][0]["country"] == "US"
    assert res["results"][1]["label"] == "Bengaluru, Karnataka, India"
    assert res["results"][1]["country"] == "IN"


def test_geocode_timeout_returns_504(monkeypatch) -> None:
    cache.clear()

    def timeout_search(*args, **kwargs):
        from apps.routing.exceptions import ProviderTimeoutError
        raise ProviderTimeoutError("tomtom", "TomTom geocoding request timed out.")

    monkeypatch.setattr("apps.geocoding.views.geocode_search", timeout_search)
    api_client = APIClient()
    response = api_client.get("/api/geocode/?q=Chicago")
    assert response.status_code == 504
