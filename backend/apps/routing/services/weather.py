"""
Open-Meteo multi-coordinate GET weather client and ETA time-alignment logic.

Implements:
- Documented comma-separated multi-coordinate HTTP GET requests in batches of 40.
- Normalization of single-location dict vs multi-location list responses.
- Dynamic verification and conversion of hourly_units (mph and inches/hr).
- Separate ETA alignment for instantaneous wind vs preceding-hour precipitation.
- Strict Unknown preservation when forecast values are None or out-of-horizon.
"""

from bisect import bisect_right
from datetime import datetime, timezone

import httpx

from apps.routing.exceptions import ProviderTimeoutError, ProviderUpstreamError

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_BATCH_SIZE = 40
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


def fetch_open_meteo_forecasts(
    coordinates: list[tuple[float, float]],
    forecast_days: int = 7,
    http_client: httpx.Client | None = None,
) -> list[dict]:
    """
    Fetch hourly forecasts for `coordinates` via Open-Meteo multi-coordinate GET batches.

    Returns one normalized forecast dict per input coordinate in identical order.
    """
    if not coordinates:
        return []
    bounded_days = min(16, max(1, int(forecast_days)))
    normalized_results: list[dict] = []

    for start in range(0, len(coordinates), OPEN_METEO_BATCH_SIZE):
        batch = coordinates[start : start + OPEN_METEO_BATCH_SIZE]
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

        try:
            if http_client is not None:
                response = http_client.get(OPEN_METEO_FORECAST_URL, params=params, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    response = client.get(OPEN_METEO_FORECAST_URL, params=params)
            response.raise_for_status()
            payload = response.json()
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                provider="open-meteo",
                message="Open-Meteo weather request timed out.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise ProviderUpstreamError(
                provider="open-meteo",
                message=f"Open-Meteo failed with HTTP {exc.response.status_code}.",
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderUpstreamError(
                provider="open-meteo",
                message="Open-Meteo returned an invalid JSON response.",
            ) from exc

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

        for item in items:
            normalized_results.append(_normalize_location_payload(item))

    return normalized_results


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
