"""Tests for Open-Meteo multi-coordinate GET batching, unit conversions, and ETA alignment."""

from datetime import datetime, timezone

import httpx
import pytest

from apps.routing.services.weather import (
    align_weather_to_eta,
    fetch_open_meteo_forecasts,
)


def test_fetch_open_meteo_batches_coordinates_by_40_and_normalizes_single_and_multi() -> None:
    batch_sizes: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        lats = request.url.params["latitude"].split(",")
        batch_sizes.append(len(lats))
        assert request.url.params["wind_speed_unit"] == "mph"
        assert request.url.params["precipitation_unit"] == "inch"
        assert "rain" in request.url.params["hourly"]
        assert "showers" in request.url.params["hourly"]
        assert "snowfall" in request.url.params["hourly"]

        sample_item = {
            "hourly_units": {
                "wind_speed_10m": "mph",
                "wind_gusts_10m": "mph",
                "rain": "inch",
                "showers": "inch",
                "snowfall": "inch",
            },
            "hourly": {
                "time": ["2026-12-14T08:00", "2026-12-14T09:00"],
                "wind_speed_10m": [20.0, 30.0],
                "wind_gusts_10m": [28.0, 38.0],
                "rain": [0.05, 0.15],
                "showers": [0.00, 0.10],
                "snowfall": [0.0, 0.0],
                "weather_code": [61, 63],
            },
        }
        if len(lats) == 1:
            return httpx.Response(200, json=sample_item)
        return httpx.Response(200, json=[sample_item for _ in lats])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    coords = [(41.0 + i * 0.01, -87.0) for i in range(41)]
    results = fetch_open_meteo_forecasts(coords, forecast_days=3, http_client=client)

    assert batch_sizes == [40, 1]
    assert len(results) == 41


def test_fetch_open_meteo_converts_metric_units_if_returned() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "hourly_units": {
                    "wind_speed_10m": "km/h",
                    "wind_gusts_10m": "km/h",
                    "rain": "mm",
                    "showers": "mm",
                    "snowfall": "cm",
                },
                "hourly": {
                    "time": ["2026-12-14T08:00"],
                    "wind_speed_10m": [100.0],
                    "wind_gusts_10m": [120.0],
                    "rain": [25.4],
                    "showers": [12.7],
                    "snowfall": [2.54],
                    "weather_code": [73],
                },
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    res = fetch_open_meteo_forecasts([(41.8, -87.6)], forecast_days=2, http_client=client)

    assert res[0]["wind_mph"][0] == pytest.approx(62.137, abs=0.01)
    assert res[0]["rain_in_hr"][0] == pytest.approx(1.0)
    assert res[0]["showers_in_hr"][0] == pytest.approx(0.5)
    assert res[0]["snow_in_hr"][0] == pytest.approx(1.0)


def test_align_weather_to_eta_interpolates_wind_and_selects_preceding_hour_precip() -> None:
    forecast = {
        "times": [
            datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc),
        ],
        "wind_mph": [20.0, 40.0],
        "wind_gusts_mph": [25.0, 50.0],
        "rain_in_hr": [0.0, 0.20],
        "showers_in_hr": [0.0, 0.10],
        "snow_in_hr": [0.0, 0.5],
        "weather_code": [3, 63],
    }

    # Exact hour 08:00 -> uses 08:00 wind & 08:00 preceding-hour accumulation.
    at_8 = align_weather_to_eta(forecast, datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc))
    assert at_8["forecast_available"] is True
    assert at_8["wind_mph"] == pytest.approx(20.0)
    assert at_8["rain_in_hr"] == 0.0

    # Mid-hour 08:30 -> linearly interpolates wind (30.0 mph), selects 09:00 bucket (08:00-09:00 window) for precip.
    at_830 = align_weather_to_eta(forecast, datetime(2026, 12, 14, 8, 30, tzinfo=timezone.utc))
    assert at_830["forecast_available"] is True
    assert at_830["wind_mph"] == pytest.approx(30.0)
    assert at_830["rain_in_hr"] == pytest.approx(0.20)
    assert at_830["showers_in_hr"] == pytest.approx(0.10)
    assert at_830["snow_in_hr"] == pytest.approx(0.5)

    # Out of horizon -> forecast_available=False.
    out_after = align_weather_to_eta(forecast, datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc))
    assert out_after == {"forecast_available": False}


def test_align_weather_preserves_none_values_without_converting_to_zero() -> None:
    forecast = {
        "times": [datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)],
        "wind_mph": [15.0],
        "wind_gusts_mph": [20.0],
        "rain_in_hr": [0.10],
        "showers_in_hr": [None],
        "snow_in_hr": [0.0],
        "weather_code": [61],
    }
    aligned = align_weather_to_eta(forecast, datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc))
    assert aligned["forecast_available"] is True
    assert aligned["showers_in_hr"] is None
