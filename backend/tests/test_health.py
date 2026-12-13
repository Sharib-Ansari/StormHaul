"""Automated tests for the Phase 1 health check endpoint and CORS behavior."""

import django
from django.test import override_settings
from rest_framework.test import APIClient


def test_health_endpoint_returns_expected_metadata() -> None:
    client = APIClient()
    response = client.get("/api/health/")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "stormhaul-backend"
    assert data["django_version"] == django.get_version()
    assert data["providers"]["primary_routing"]["name"] == "tomtom"
    assert data["providers"]["fallback_routing"]["name"] == "here"
    assert data["providers"]["weather"]["name"] == "open-meteo"
    assert data["providers"]["weather"]["configured"] is True


@override_settings(TOMTOM_API_KEY="secret-test-key", HERE_API_KEY="secret-here-key")
def test_health_endpoint_never_exposes_raw_api_keys() -> None:
    client = APIClient()
    response = client.get("/api/health/")

    assert response.status_code == 200
    raw_body = response.content.decode("utf-8")
    assert "secret-test-key" not in raw_body
    assert "secret-here-key" not in raw_body
    data = response.json()
    assert data["providers"]["primary_routing"]["configured"] is True
    assert data["providers"]["fallback_routing"]["configured"] is True


def test_health_endpoint_includes_cors_headers_for_allowed_origin() -> None:
    client = APIClient()
    response = client.get("/api/health/", HTTP_ORIGIN="http://localhost:5173")

    assert response.status_code == 200
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
