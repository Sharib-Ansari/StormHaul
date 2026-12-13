"""HTTP views for the routing app (Phase 1: health check endpoint)."""

import sys

import django
from django.conf import settings
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """
    Lightweight readiness check used by the React frontend and deployment probes.

    Only exposes non-sensitive status metadata and boolean configuration flags
    so third-party API credentials are never leaked to clients.
    """

    def get(self, request: Request) -> Response:
        payload = {
            "status": "ok",
            "service": "stormhaul-backend",
            "django_version": django.get_version(),
            "python_version": sys.version.split()[0],
            "providers": {
                "primary_routing": {
                    "name": "tomtom",
                    "configured": bool(settings.TOMTOM_API_KEY),
                },
                "fallback_routing": {
                    "name": "here",
                    "configured": bool(settings.HERE_API_KEY),
                },
                "weather": {
                    "name": "open-meteo",
                    "configured": True,  # Open-Meteo non-commercial API requires no key.
                },
            },
        }
        return Response(payload, status=status.HTTP_200_OK)
