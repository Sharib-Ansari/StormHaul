"""TomTom Search / Geocoding API client with server-side caching."""

from urllib.parse import quote

import httpx
from django.conf import settings
from django.core.cache import cache

from apps.routing.exceptions import (
    ProviderConfigError,
    ProviderTimeoutError,
    ProviderUpstreamError,
)

TOMTOM_SEARCH_BASE_URL = "https://api.tomtom.com/search/2/search"
GEOCODE_CACHE_TTL_SECONDS = 60 * 60 * 24  # 24 hours


def geocode_search(
    query: str,
    limit: int = 5,
    http_client: httpx.Client | None = None,
) -> dict:
    """
    Search for location suggestions using the TomTom Search API.

    The TOMTOM_API_KEY stays strictly on the Django server and is never sent to React.
    """
    cleaned_query = query.strip()
    if len(cleaned_query) < 2:
        raise ValueError("Search query must contain at least 2 characters.")
    if not 1 <= limit <= 10:
        raise ValueError("limit must be between 1 and 10.")

    cache_key = f"geocode:tomtom:{limit}:{cleaned_query.lower()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    api_key = getattr(settings, "TOMTOM_API_KEY", "")
    if not api_key:
        raise ProviderConfigError(
            provider="tomtom",
            message=(
                "TOMTOM_API_KEY is not configured in backend/.env. "
                "Add a TomTom Developer API key to enable location search."
            ),
        )

    encoded_query = quote(cleaned_query, safe="")
    url = f"{TOMTOM_SEARCH_BASE_URL}/{encoded_query}.json"
    params = {
        "key": api_key,
        "limit": limit,
        "typeahead": "true",
    }

    try:
        if http_client is not None:
            response = http_client.get(url, params=params, timeout=10.0)
        else:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise ProviderTimeoutError(
            provider="tomtom",
            message="TomTom geocoding request timed out.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise ProviderUpstreamError(
            provider="tomtom",
            message=f"TomTom geocoding failed with HTTP {exc.response.status_code}.",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderUpstreamError(
            provider="tomtom",
            message="TomTom geocoding returned an invalid response.",
        ) from exc

    results = []
    for item in payload.get("results", []):
        position = item.get("position") or {}
        lat = position.get("lat")
        lng = position.get("lon")
        address = item.get("address") or {}
        poi = item.get("poi") or {}
        label = address.get("freeformAddress") or poi.get("name")
        if lat is None or lng is None or not label:
            continue
        results.append(
            {
                "label": str(label),
                "lat": float(lat),
                "lng": float(lng),
                "country": address.get("countryCode", ""),
            }
        )

    formatted = {
        "query": cleaned_query,
        "provider": "tomtom",
        "attribution": "© TomTom",
        "results": results[:limit],
    }
    cache.set(cache_key, formatted, GEOCODE_CACHE_TTL_SECONDS)
    return formatted
