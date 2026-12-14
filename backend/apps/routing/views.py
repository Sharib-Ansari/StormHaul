"""HTTP views for the routing app (health check and route weather-risk analysis)."""

import sys

import django
from django.conf import settings
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.geocoding.client import geocode_search
from apps.routing.exceptions import ProviderError
from apps.routing.serializers import RouteAnalyzeRequestSerializer
from apps.routing.services.analyzer import analyze_trip
from apps.routing.services.checkpoints import haversine_miles


class HealthCheckView(APIView):
    """
    Lightweight readiness check used by the React frontend and deployment probes.

    Only exposes non-sensitive status metadata and boolean configuration flags
    so third-party API credentials are never leaked to clients.
    """

    def get(self, request: Request) -> Response:
        tomtom_configured = bool(settings.TOMTOM_API_KEY)
        here_configured = bool(settings.HERE_API_KEY)
        payload = {
            "status": "ok",
            "service": "stormhaul-backend",
            "django_version": django.get_version(),
            "python_version": sys.version.split()[0],
            "providers": {
                "geocoding": {
                    "name": "tomtom",
                    "configured": tomtom_configured,
                },
                "primary_routing": {
                    "name": "tomtom",
                    "configured": tomtom_configured,
                },
                "fallback_routing": {
                    "name": "here",
                    "configured": here_configured,
                },
                "weather": {
                    "name": "open-meteo",
                    "configured": True,
                },
            },
        }
        return Response(payload, status=status.HTTP_200_OK)


def _resolve_location(location_input: dict, field_name: str) -> dict:
    """Resolve a query-only location via geocoding if coordinates weren't supplied."""
    if "lat" in location_input and "lng" in location_input:
        return location_input

    geo_data = geocode_search(query=location_input["query"], limit=1)
    matches = geo_data.get("results") or []
    if not matches:
        raise ValueError(f"Could not find coordinates for {field_name}: '{location_input['query']}'.")
    best = matches[0]
    return {
        "label": best["label"],
        "lat": best["lat"],
        "lng": best["lng"],
    }


class RouteAnalyzeView(APIView):
    """Analyze up to 3 truck routes with weather risk, ranking, and 0-48h heatmap."""

    def post(self, request: Request) -> Response:
        serializer = RouteAnalyzeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        validated = serializer.validated_data

        try:
            origin = _resolve_location(validated["origin"], "origin")
            destination = _resolve_location(validated["destination"], "destination")
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except ProviderError as exc:
            error_body = {
                "detail": exc.message,
                "provider": exc.provider,
                "error_code": exc.error_code,
            }
            if exc.fallback_note:
                error_body["fallback_note"] = exc.fallback_note
            return Response(error_body, status=exc.status_code)

        if (
            haversine_miles(
                origin["lat"], origin["lng"], destination["lat"], destination["lng"]
            )
            < 0.5
        ):
            return Response(
                {"detail": "Origin and destination must be at least 0.5 miles apart."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            analysis = analyze_trip(
                origin=origin,
                destination=destination,
                departure_time=validated["departure_time"],
                load_weight_lbs=float(validated["load_weight_lbs"]),
                checkpoint_interval_miles=int(validated["checkpoint_interval_miles"]),
            )
        except ProviderError as exc:
            error_body = {
                "detail": exc.message,
                "provider": exc.provider,
                "error_code": exc.error_code,
            }
            if exc.fallback_note:
                error_body["fallback_note"] = exc.fallback_note
            return Response(error_body, status=exc.status_code)

        return Response(analysis, status=status.HTTP_200_OK)
