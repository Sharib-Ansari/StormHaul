# StormHaul Architecture (Final — Phases 1–5)

## 1. Architectural Pattern: React SPA + Django Backend-for-Frontend (BFF)

StormHaul separates the user interface (**React + JavaScript + Vite**) from external API calls, geospatial resampling, and risk rules (**Django 5.2 LTS + Django REST Framework**):

```text
+----------------------------------+         HTTP / JSON (CORS)        +------------------------------------------+
|  React Frontend (localhost:5173) |  ------------------------------>  |  Django REST API (localhost:8000)        |
|  - src/api/client.js             |  <------------------------------  |  - apps/geocoding/client.py (TomTom)     |
|  - src/App.jsx                   |   /api/health, /geocode, /analyze |  - apps/routing/providers/ (TomTom/HERE) |
+----------------------------------+                                   |  - apps/routing/services/ (Weather/Risk) |
                                                                       +------------------------------------------+
                                                                              |                     |
                                                                              v                     v
                                                                     TomTom / HERE APIs     Open-Meteo API
```

### Why Use a BFF Architecture?
1. **API Key Security:** Secret keys (`TOMTOM_API_KEY`, `HERE_API_KEY`) stay exclusively on the Django server (`backend/.env`). Browser JavaScript never sees them.
2. **Testability:** Checkpoint math, weather alignment, risk thresholds, and ranking live in deterministic Python modules tested independently with mocked HTTP fixtures.
3. **Stateless Caching:** Django uses `LocMemCache` (e.g., 24h geocode caching) without needing an external PostgreSQL or Redis server.

---

## 2. Backend Module Responsibilities (Phases 1–3)

| File | Responsibility |
| :--- | :--- |
| `backend/config/settings.py` | Loads `.env`, enforces `SECRET_KEY` when `DEBUG=False`, configures CORS, DRF throttling, `LocMemCache`, and server-only provider keys. |
| `backend/apps/geocoding/client.py` | Calls TomTom Search API (`typeahead=true`), caches results, and returns `{ label, lat, lng }`. |
| `backend/apps/routing/providers/tomtom.py` | Primary `travelMode=truck` routing (`maxAlternatives=2`), inspects `sectionType=travelMode` sections and rejects `"other"` segments. |
| `backend/apps/routing/providers/here.py` | Fallback HERE Routing v8 (`transportMode=truck`, `alternatives=2`), decodes Flexible Polylines (`flexpolyline.py`), extracts `spans` timing anchors. |
| `backend/apps/routing/providers/selector.py` | Coordinates primary + fallback routing, deduplicates overlapping corridors, and produces honest notices if `< 3` truck routes exist. |
| `backend/apps/routing/services/checkpoints.py` | Resamples polylines every `10/25/50` miles, aligns Haversine curves to provider road distance, and interpolates piecewise ETAs. |
| `backend/apps/routing/services/weather.py` | Calls Open-Meteo via multi-coordinate `GET` batches of `40`, normalizes units (`mph`, `inch`), and aligns instantaneous wind vs. preceding-hour precipitation to ETAs. |
| `backend/apps/routing/services/risk_engine.py` | Sums `rain + showers`, keeps `snowfall` separate, applies cargo-weight overrides, preserves `Unknown` for missing values, and totals route miles. |
| `backend/apps/routing/services/ranking.py` | Enforces `is_safe_eligible = (no_travel_miles == 0 and unknown_miles == 0)` and sorts eligible routes by the 4 assessment priorities. |
| `backend/apps/routing/services/heatmap.py` | Builds a deduplicated corridor grid and `0–48h` departure-relative intensity matrix (`0.00..1.00`, `None` for `Unknown`). |
| `backend/apps/routing/services/analyzer.py` | Orchestrates routing $\rightarrow$ checkpoints $\rightarrow$ weather $\rightarrow$ risk $\rightarrow$ ranking $\rightarrow$ heatmap. |

---

## 3. Frontend Component Responsibilities (Phase 4)

| File | Responsibility |
| :--- | :--- |
| `frontend/src/api/client.js` | Centralizes typed-free JS `fetch()` calls (`/api/health/`, `/api/geocode/`, `/api/routes/analyze/`) with `AbortSignal`. |
| `frontend/src/App.jsx` | Coordinates top-level React state (`analysis`, `selectedRouteId`, `sliderHour`, `isPlaying`, `focusedCheckpoint`). |
| `frontend/src/components/LocationInput.jsx` & `TripForm.jsx` | Debounced TomTom autocomplete, form validation, cargo weight input, and `10 / 25 / 50` mile interval selector. |
| `frontend/src/components/SafetyBanner.jsx` & `RouteList.jsx` | Displays `RECOMMENDED`, `NO_SAFE_ROUTE`, `INSUFFICIENT_FORECAST_COVERAGE`, and per-route risk/distance metrics. |
| `frontend/src/components/StormMap.jsx` & `HeatmapSlider.jsx` | Renders MapLibre GL JS GeoJSON routes, checkpoints/popups, and the `0–48h` corridor heatmap overlay. |
| `frontend/src/components/CheckpointDrawer.jsx` & `AttributionFooter.jsx` | Scrollable checkpoint table and required CARTO/OSM/TomTom/HERE/Open-Meteo attributions. |

---

## 4. Production & Zero-Budget Deployment Notes
- **WSGI & Proxy Headers:** `backend/Procfile` runs Gunicorn with `--workers 1` so `LocMemCache` remains consistent on Render's free 512 MB instance. When `DJANGO_DEBUG=False`, `settings.py` sets `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SECURE_SSL_REDIRECT = False` (Render handles HTTP-to-HTTPS redirection at its edge), and `SECURE_HSTS_SECONDS = 0` initially. Because DRF configures `DEFAULT_AUTHENTICATION_CLASSES = []` (no `SessionAuthentication`), `CSRF_TRUSTED_ORIGINS` is not required for the existing stateless endpoints.
- **Stale-State & XSS Safety:** `App.jsx` clears previous analysis state on new requests/failures, and `StormMap.jsx` escapes all interpolated popup strings (`&`, `<`, `>`, `"`, `'`) before passing HTML to MapLibre `Popup.setHTML()`.

---

## 3. Security & Provider Scope Notes
- **CORS:** `django-cors-headers` restricts browser cross-origin access to `CORS_ALLOWED_ORIGINS`.
- **Generic Truck Routing Limitation:** Generic `travelMode=truck` / `transportMode=truck` routing honors standard commercial truck road classifications, while `load_weight_lbs` is applied solely to weather/load risk rules. Without gross vehicle weight, height, width, length, and axle weight inputs, generic truck routing cannot verify physical bridge clearances or weight-restricted structures.
- **Required Attributions:** Surfaces `© TomTom`, `© HERE` (when fallback is used), and `Weather data by Open-Meteo.com (CC BY 4.0)`.
