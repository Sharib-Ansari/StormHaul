"""TomTom Search / Geocoding API client with server-side caching and disambiguation."""

import logging
from urllib.parse import quote

import httpx
from django.conf import settings
from django.core.cache import cache

from apps.routing.exceptions import (
    ProviderConfigError,
    ProviderTimeoutError,
    ProviderUpstreamError,
)

logger = logging.getLogger(__name__)

TOMTOM_SEARCH_BASE_URL = "https://api.tomtom.com/search/2/search"
GEOCODE_CACHE_TTL_SECONDS = 60 * 60 * 24  # 24 hours

US_STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine",
    "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska",
    "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}


def format_disambiguated_label(address: dict, poi_name: str | None = None) -> str:
    """
    Build a clear, unambiguous location label (e.g. 'China, ME' -> 'China, Maine, USA').
    """
    raw_label = str(address.get("freeformAddress") or poi_name or "").strip()
    if not raw_label:
        return ""

    country_code = str(address.get("countryCode") or "").strip().upper()
    country_name = str(address.get("country") or "").strip()
    subdivision_code = str(address.get("countrySubdivision") or "").strip()
    subdivision_name = str(address.get("countrySubdivisionName") or "").strip()

    label = raw_label

    # Expand abbreviated state/subdivision codes like "China, ME" -> "China, Maine"
    # when the full name is available (avoiding altering "Chicago, IL, USA").
    if subdivision_code and len(subdivision_code) <= 3:
        expanded_name = subdivision_name or (
            US_STATE_NAMES.get(subdivision_code.upper(), "")
            if country_code == "US"
            else ""
        )
        suffix = f", {subdivision_code}"
        if expanded_name and label.endswith(suffix):
            label = f"{label[:-len(suffix)]}, {expanded_name}"

    display_country = "USA" if country_code == "US" else (country_name or country_code)
    if display_country:
        lower_label = label.lower()
        country_aliases = [display_country.lower()]
        if country_name:
            country_aliases.append(country_name.lower())
        if country_code:
            country_aliases.append(country_code.lower())

        already_has_country = any(
            lower_label.endswith(f", {alias}") or lower_label == alias
            for alias in country_aliases
            if alias
        )
        if not already_has_country:
            label = f"{label}, {display_country}"

    return label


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

    cache_key = f"geocode:tomtom:v2:{limit}:{cleaned_query.lower()}"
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
        logger.warning("TomTom geocoding request timed out for query '%s'.", cleaned_query)
        raise ProviderTimeoutError(
            provider="tomtom",
            message="TomTom geocoding request timed out.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code
        logger.warning("TomTom geocoding failed with HTTP %s.", status_code)
        if status_code in (401, 403):
            raise ProviderUpstreamError(
                provider="tomtom",
                message="TomTom geocoding authentication failed. Check TOMTOM_API_KEY in backend/.env.",
                error_code="TOMTOM_AUTH_ERROR",
            ) from exc
        raise ProviderUpstreamError(
            provider="tomtom",
            message=f"TomTom geocoding failed with HTTP {status_code}.",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("TomTom geocoding returned an invalid response: %s", type(exc).__name__)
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
        label = format_disambiguated_label(address, poi.get("name"))
        if lat is None or lng is None or not label:
            continue
        results.append(
            {
                "label": label,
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
