"""
Open-Meteo multi-coordinate GET weather client and ETA time-alignment logic.

Implements:
- Documented comma-separated multi-coordinate HTTP GET requests in batches of 40.
- In-request coordinate deduplication & Django cache reuse at 0.01° (~1.1 km) resolution.
- Request pacing between multi-batch GET requests to avoid burst rate limits.
- Bounded HTTP 429 Retry-After handling with graceful fallback to Unknown forecasts.
- Normalization of single-location dict vs multi-location list responses.
- Dynamic verification and conversion of hourly_units (mph and inches/hr).
- Separate ETA alignment for instantaneous wind vs preceding-hour precipitation.
- Strict Unknown preservation when forecast values are None or out-of-horizon.
"""

from bisect import bisect_right
from collections.abc import Callable
from datetime import datetime, timezone
import time

from django.core.cache import cache
import httpx

from apps.routing.exceptions import ProviderTimeoutError, ProviderUpstreamError

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_BATCH_SIZE = 40
OPEN_METEO_COORD_PRECISION = 2
OPEN_METEO_CACHE_TTL_SECONDS = 900
OPEN_METEO_BATCH_DELAY_SECONDS = 0.25
OPEN_METEO_MAX_RATE_LIMIT_RETRIES = 1
OPEN_METEO_MAX_RETRY_AFTER_SECONDS = 5.0
OPEN_METEO_HOURLY_VARS = (
    "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall,weather_code"
)

KMH_TO_MPH = 0.6213711922
MS_TO_MPH = 2.2369362921
KN_TO_MPH = 1.1507794480
MM_PER_INCH = 25.4
CM_PER_INCH = 2.54


def _convert_wind_to_mph(value: float | None, unit: str | None) -> float | None:
    if value is None:
        return None
    numeric = float(value)
    cleaned_unit = (unit or "mph").strip().lower()
    if cleaned_unit in ("mph", "mp/h"):
        return numeric
    if cleaned_unit in ("km/h", "kmh"):
        return numeric * KMH_TO_MPH
    if cleaned_unit in ("m/s", "ms"):
        return numeric * MS_TO_MPH
    if cleaned_unit in ("kn", "knots"):
        return numeric * KN_TO_MPH
    raise ValueError(f"Unsupported wind speed unit from weather provider: {unit}")


def _convert_precip_to_inch(
    value: float | None,
    unit: str | None,
    *,
    is_snow: bool = False,
) -> float | None:
    if value is None:
        return None
    numeric = float(value)
    cleaned_unit = (unit or "inch").strip().lower()
    if cleaned_unit in ("inch", "in", "inches"):
        return numeric
    if cleaned_unit == "mm":
        return numeric / MM_PER_INCH
    if cleaned_unit == "cm":
        return numeric / CM_PER_INCH
    raise ValueError(
        f"Unsupported {'snowfall' if is_snow else 'precipitation'} unit: {unit}"
    )


def _parse_iso_utc(timestamp: str) -> datetime:
    cleaned = timestamp.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    parsed = datetime.fromisoformat(cleaned)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _normalize_location_payload(raw_item: dict) -> dict:
    """Convert one Open-Meteo location payload into UTC datetimes and inch/mph arrays."""
    hourly = raw_item.get("hourly") or {}
    units = raw_item.get("hourly_units") or {}
    raw_times = hourly.get("time") or []

    times = [_parse_iso_utc(ts) for ts in raw_times]
    wind_unit = units.get("wind_speed_10m", "mph")
    gust_unit = units.get("wind_gusts_10m", wind_unit)
    rain_unit = units.get("rain", "inch")
    showers_unit = units.get("showers", rain_unit)
    snow_unit = units.get("snowfall", "inch")

    raw_wind = hourly.get("wind_speed_10m") or [None] * len(times)
    raw_gusts = hourly.get("wind_gusts_10m") or [None] * len(times)
    raw_rain = hourly.get("rain") or [None] * len(times)
    raw_showers = hourly.get("showers") or [None] * len(times)
    raw_snow = hourly.get("snowfall") or [None] * len(times)
    raw_codes = hourly.get("weather_code") or [None] * len(times)

    return {
        "times": times,
        "wind_mph": [_convert_wind_to_mph(v, wind_unit) for v in raw_wind],
        "wind_gusts_mph": [_convert_wind_to_mph(v, gust_unit) for v in raw_gusts],
        "rain_in_hr": [_convert_precip_to_inch(v, rain_unit) for v in raw_rain],
        "showers_in_hr": [_convert_precip_to_inch(v, showers_unit) for v in raw_showers],
        "snow_in_hr": [_convert_precip_to_inch(v, snow_unit, is_snow=True) for v in raw_snow],
        "weather_code": [int(v) if v is not None else None for v in raw_codes],
    }


def _empty_unavailable_forecast() -> dict:
    """Return an empty forecast structure so downstream aligns to forecast_available=False."""
    return {
        "times": [],
        "wind_mph": [],
        "wind_gusts_mph": [],
        "rain_in_hr": [],
        "showers_in_hr": [],
        "snow_in_hr": [],
        "weather_code": [],
    }


def _coord_cache_key(lat: float, lng: float, forecast_days: int) -> tuple[tuple[float, float], str]:
    snapped = (round(float(lat), OPEN_METEO_COORD_PRECISION), round(float(lng), OPEN_METEO_COORD_PRECISION))
    key = f"stormhaul:om:v1:{snapped[0]:.2f}:{snapped[1]:.2f}:{forecast_days}"
    return snapped, key


def _parse_retry_after_seconds(header_value: str | None) -> float | None:
    """Parse numeric Retry-After seconds; return None if missing or non-numeric."""
    if not header_value:
        return None
    try:
        seconds = float(header_value.strip())
    except ValueError:
        return None
    return max(0.0, seconds)


def _execute_open_meteo_batch(
    params: dict,
    *,
    http_client: httpx.Client | None,
    sleep_fn: Callable[[float], None],
) -> tuple[list[dict] | dict | None, int, bool]:
    """
    Execute one Open-Meteo batch GET with at most one bounded 429 retry.

    Returns (payload, retries_performed, rate_limited).
    """
    retries = 0
    for attempt in range(OPEN_METEO_MAX_RATE_LIMIT_RETRIES + 1):
        try:
            if http_client is not None:
                response = http_client.get(OPEN_METEO_FORECAST_URL, params=params, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    response = client.get(OPEN_METEO_FORECAST_URL, params=params)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                provider="open-meteo",
                message="Open-Meteo weather request timed out.",
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderUpstreamError(
                provider="open-meteo",
                message="Open-Meteo weather request failed.",
            ) from exc

        if response.status_code == 429:
            retry_after = _parse_retry_after_seconds(response.headers.get("Retry-After"))
            wait_seconds = 1.0 if retry_after is None else retry_after
            can_retry = (
                attempt < OPEN_METEO_MAX_RATE_LIMIT_RETRIES
                and wait_seconds <= OPEN_METEO_MAX_RETRY_AFTER_SECONDS
            )
            if can_retry:
                retries += 1
                if wait_seconds > 0:
                    sleep_fn(wait_seconds)
                continue
            return None, retries, True

        try:
            response.raise_for_status()
            return response.json(), retries, False
        except httpx.HTTPStatusError as exc:
            raise ProviderUpstreamError(
                provider="open-meteo",
                message=f"Open-Meteo failed with HTTP {exc.response.status_code}.",
            ) from exc
        except ValueError as exc:
            raise ProviderUpstreamError(
                provider="open-meteo",
                message="Open-Meteo returned an invalid JSON response.",
            ) from exc

    return None, retries, True


def fetch_open_meteo_forecasts(
    coordinates: list[tuple[float, float]],
    forecast_days: int = 7,
    http_client: httpx.Client | None = None,
    *,
    use_cache: bool | None = None,
    request_delay_seconds: float | None = None,
    sleep_fn: Callable[[float], None] | None = None,
    diagnostics: dict | None = None,
) -> list[dict]:
    """
    Fetch hourly forecasts for `coordinates` via Open-Meteo multi-coordinate GET batches.

    Applies coordinate deduplication, Django cache reuse (enabled by default in live runs),
    pacing between batches, and bounded Retry-After handling on HTTP 429 (degrading
    remaining uncached points gracefully to Unknown instead of crashing or spamming).
    Returns one normalized forecast dict per input coordinate in identical order.
    """
    if not coordinates:
        return []

    bounded_days = min(16, max(1, int(forecast_days)))
    resolved_use_cache = (http_client is None) if use_cache is None else bool(use_cache)
    resolved_delay = (
        0.0
        if (http_client is not None and request_delay_seconds is None)
        else (OPEN_METEO_BATCH_DELAY_SECONDS if request_delay_seconds is None else float(request_delay_seconds))
    )
    sleep = sleep_fn or time.sleep

    # Deduplicate coordinates at 0.01° (~1.1 km) resolution and satisfy hits from cache first.
    coord_slots: list[str] = []
    unique_misses: list[tuple[float, float]] = []
    unique_keys: list[str] = []
    key_to_miss_idx: dict[str, int] = {}
    cached_by_key: dict[str, dict] = {}

    for lat, lng in coordinates:
        snapped, cache_key = _coord_cache_key(lat, lng, bounded_days)
        coord_slots.append(cache_key)
        if cache_key in cached_by_key or cache_key in key_to_miss_idx:
            continue
        if resolved_use_cache:
            cached_payload = cache.get(cache_key)
            if cached_payload is not None:
                cached_by_key[cache_key] = cached_payload
                continue
        key_to_miss_idx[cache_key] = len(unique_misses)
        unique_misses.append(snapped)
        unique_keys.append(cache_key)

    fetched_by_key: dict[str, dict] = dict(cached_by_key)
    batches_sent = 0
    retries_performed = 0
    rate_limited = False

    for batch_idx, start in enumerate(range(0, len(unique_misses), OPEN_METEO_BATCH_SIZE)):
        batch = unique_misses[start : start + OPEN_METEO_BATCH_SIZE]
        batch_keys = unique_keys[start : start + OPEN_METEO_BATCH_SIZE]

        if batch_idx > 0 and resolved_delay > 0:
            sleep(resolved_delay)

        lat_param = ",".join(f"{lat:.5f}" for lat, _ in batch)
        lng_param = ",".join(f"{lng:.5f}" for _, lng in batch)
        params = {
            "latitude": lat_param,
            "longitude": lng_param,
            "hourly": OPEN_METEO_HOURLY_VARS,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "UTC",
            "forecast_days": bounded_days,
        }

        batches_sent += 1
        payload, batch_retries, hit_rate_limit = _execute_open_meteo_batch(
            params,
            http_client=http_client,
            sleep_fn=sleep,
        )
        retries_performed += batch_retries

        if hit_rate_limit or payload is None:
            rate_limited = True
            # Stop immediately so remaining batches do not worsen HTTP 429 throttling.
            for remaining_key in unique_keys[start:]:
                fetched_by_key[remaining_key] = _empty_unavailable_forecast()
            break

        # Open-Meteo returns a dict for 1 coordinate, or a list of dicts for >= 2 coordinates.
        items = payload if isinstance(payload, list) else [payload]
        if len(items) != len(batch):
            raise ProviderUpstreamError(
                provider="open-meteo",
                message=(
                    f"Expected {len(batch)} location forecasts from Open-Meteo, "
                    f"received {len(items)}."
                ),
            )

        for key, item in zip(batch_keys, items):
            normalized = _normalize_location_payload(item)
            fetched_by_key[key] = normalized
            if resolved_use_cache:
                cache.set(key, normalized, OPEN_METEO_CACHE_TTL_SECONDS)

    if diagnostics is not None:
        diagnostics.update(
            {
                "input_coordinates": len(coordinates),
                "unique_uncached_coordinates": len(unique_misses),
                "cache_hits": len(cached_by_key),
                "batches_sent": batches_sent,
                "retries_performed": retries_performed,
                "rate_limited": rate_limited,
            }
        )

    return [fetched_by_key[key] for key in coord_slots]


def align_weather_to_eta(location_forecast: dict | None, eta: datetime) -> dict:
    """
    Align hourly Open-Meteo data to a checkpoint's exact UTC ETA.

    Time semantics:
    - wind_speed_10m is instantaneous at each hour -> linearly interpolated between
      floor_hour(eta) and ceil_hour(eta).
    - rain, showers, snowfall, and wind_gusts_10m represent the preceding hour
      (T_{h-1}, T_h] -> select T_floor when eta lands exactly on the hour, or
      T_ceil when eta falls strictly inside (T_floor, T_ceil].
    - Out-of-horizon ETAs return forecast_available=False (never extrapolated).
    """
    if not location_forecast or not location_forecast.get("times"):
        return {"forecast_available": False}

    eta_utc = (
        eta.replace(tzinfo=timezone.utc)
        if eta.tzinfo is None
        else eta.astimezone(timezone.utc)
    )
    times: list[datetime] = location_forecast["times"]

    if eta_utc < times[0] or eta_utc > times[-1]:
        return {"forecast_available": False}

    # Find indices bracketing eta_utc: times[floor_idx] <= eta_utc <= times[ceil_idx].
    pos = bisect_right(times, eta_utc)
    floor_idx = max(0, pos - 1)
    if times[floor_idx] == eta_utc:
        ceil_idx = floor_idx
    else:
        ceil_idx = min(len(times) - 1, pos)

    # Instantaneous wind interpolation.
    w0 = location_forecast["wind_mph"][floor_idx]
    w1 = location_forecast["wind_mph"][ceil_idx]
    if w0 is None or w1 is None:
        wind_mph = None
    elif floor_idx == ceil_idx:
        wind_mph = float(w0)
    else:
        span_seconds = (times[ceil_idx] - times[floor_idx]).total_seconds()
        alpha = (eta_utc - times[floor_idx]).total_seconds() / span_seconds if span_seconds > 0 else 0.0
        wind_mph = float(w0) * (1.0 - alpha) + float(w1) * alpha

    # Preceding-hour bucket selection for rain, showers, snowfall, and gusts.
    precip_idx = floor_idx if times[floor_idx] == eta_utc else ceil_idx

    return {
        "forecast_available": True,
        "wind_mph": round(wind_mph, 2) if wind_mph is not None else None,
        "wind_gusts_mph": location_forecast["wind_gusts_mph"][precip_idx],
        "rain_in_hr": location_forecast["rain_in_hr"][precip_idx],
        "showers_in_hr": location_forecast["showers_in_hr"][precip_idx],
        "snow_in_hr": location_forecast["snow_in_hr"][precip_idx],
        "weather_code": location_forecast["weather_code"][precip_idx],
    }
