# StormHaul REST API Reference (Phase 3)

Base URL (local development): `http://localhost:8000/api`

---

## 1. `GET /api/health/`
Returns service status, runtime versions, and boolean configuration flags for external providers (never raw API keys).

### Response (`200 OK`)
```json
{
  "status": "ok",
  "service": "stormhaul-backend",
  "django_version": "5.2.20",
  "python_version": "3.13.7",
  "providers": {
    "geocoding": { "name": "tomtom", "configured": true },
    "primary_routing": { "name": "tomtom", "configured": true },
    "fallback_routing": { "name": "here", "configured": true },
    "weather": { "name": "open-meteo", "configured": true }
  }
}
```

---

## 2. `GET /api/geocode/?q=<query>&limit=5`
Proxies location autocomplete queries to TomTom Search API server-side (cached 24h in `LocMemCache`).

- `q` *(required)*: Search text, minimum 2 characters.
- `limit` *(optional, default `5`)*: Integer between `1` and `10`.

### Response (`200 OK`)
```json
{
  "query": "Chicago",
  "provider": "tomtom",
  "attribution": "© TomTom",
  "results": [
    {
      "label": "Chicago, IL, USA",
      "lat": 41.8781,
      "lng": -87.6298,
      "country": "US"
    }
  ]
}
```

### Error Responses
- `400 Bad Request`: Invalid `q` or `limit`.
- `503 Service Unavailable`: `TOMTOM_API_KEY` is not configured in `backend/.env`.
- `504 Gateway Timeout` / `502 Bad Gateway`: TomTom timeout or upstream error.

---

## 3. `POST /api/routes/analyze/`
Computes up to 3 verified truck routes, resamples checkpoints at `10 / 25 / 50` miles, fetches Open-Meteo hourly forecasts, classifies weather & load-weight risks, enforces the `No Travel` and `Unknown` safety gates, and returns the separate `0–48h` corridor heatmap matrix.

### Request Body
```json
{
  "origin": { "label": "Chicago, IL", "lat": 41.8781, "lng": -87.6298 },
  "destination": { "label": "Denver, CO", "lat": 39.7392, "lng": -104.9903 },
  "departure_time": "2026-12-14T08:00:00Z",
  "load_weight_lbs": 42000,
  "checkpoint_interval_miles": 25
}
```
*(Strings such as `"origin": "Chicago, IL"` are also accepted and auto-resolved via TomTom geocoding.)*

### Validation Rules
- `departure_time`: Must not be older than 1 hour in the past or more than 15 days ahead.
- `load_weight_lbs`: `0` to `200,000` (used exclusively for weather/load risk rules).
- `checkpoint_interval_miles`: Must be `10`, `25`, or `50` (default `25`).
- Origin and destination must be at least `0.5` miles apart.

### Response (`200 OK`)
- `recommendation_status`: `"RECOMMENDED"` | `"NO_SAFE_ROUTE"` | `"INSUFFICIENT_FORECAST_COVERAGE"`
- `recommended_route_id`: ID of winning safe-eligible route, or `null` if zero routes pass the safety gate.
- `has_no_safe_route` / `has_insufficient_forecast_coverage`: Explicit safety-gate booleans.
- `routing_provider_used`: `"tomtom"`, `"here"`, or `"tomtom+here"`.
- `route_count_notice` / `truck_mode_notice` / `vehicle_restriction_note`: Honest operational notices.
- `attributions`: Provider copyright & CC BY 4.0 attribution strings.
- `routes[*]`: Ordered routes with `rank`, `is_safe_eligible`, `is_recommended`, GeoJSON `geometry`, `summary` (miles by risk level, `average_risk_score`, `duration_seconds`, `eta`), and `checkpoints[*]`.
- `heatmap`: `{ "start_time", "hours": [0..48], "points": [[lng, lat], ...], "weights": [[0.00|0.25|0.50|0.75|1.00|null, ...]], "out_of_horizon_hours": [...] }`.

### Error Responses (`POST /api/routes/analyze/`)
- `400 Bad Request`: Validation error (invalid interval, weight, departure window, or identical endpoints).
- `422 Unprocessable Entity`: `NO_ROUTE_FOUND` or `ROUTING_COVERAGE_LIMITATION` (e.g., origin and destination separated by oceans or outside routable coverage). Includes `detail`, `provider`, `error_code`, and optional `fallback_note` if HERE fallback is unconfigured.
- `502 Bad Gateway` / `503 Service Unavailable` / `504 Gateway Timeout`: Authentication failure (`TOMTOM_AUTH_ERROR` / `HERE_AUTH_ERROR`), missing keys (`PROVIDER_NOT_CONFIGURED`), or upstream timeout (`UPSTREAM_TIMEOUT`).
