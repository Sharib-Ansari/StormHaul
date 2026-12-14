"""DRF view for GET /api/geocode/."""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.routing.exceptions import ProviderError

from .client import geocode_search


class GeocodeSearchView(APIView):
    """Proxy location autocomplete queries through Django to keep API keys private."""

    def get(self, request: Request) -> Response:
        query = request.query_params.get("q", "").strip()
        if len(query) < 2:
            return Response(
                {"detail": "Query parameter 'q' must be at least 2 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_limit = request.query_params.get("limit", "5")
        try:
            limit = int(raw_limit)
        except ValueError:
            return Response(
                {"detail": "Query parameter 'limit' must be an integer."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not 1 <= limit <= 10:
            return Response(
                {"detail": "Query parameter 'limit' must be between 1 and 10."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            data = geocode_search(query=query, limit=limit)
        except ProviderError as exc:
            return Response(
                {"detail": exc.message, "provider": exc.provider},
                status=exc.status_code,
            )

        return Response(data, status=status.HTTP_200_OK)
