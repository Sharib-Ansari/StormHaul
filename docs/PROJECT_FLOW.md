# StormHaul — End-to-End Application Flow

This document traces a complete request through StormHaul from user input in React to MapLibre WebGL rendering.

---

## 1. Location Autocomplete Flow (`GET /api/geocode/`)
1. The user types into **Origin** or **Destination** inside `frontend/src/components/LocationInput.jsx`.
2. After a `350ms` debounce (and cancelling any stale fetch via `AbortController`), `searchLocations()` in `frontend/src/api/client.js` sends `GET /api/geocode/?q=<query>&limit=5`.
3. `GeocodeSearchView` (`backend/apps/geocoding/views.py`) validates `q` ($\ge 2$ chars) and `limit` (`1..10`) and calls `geocode_search()` (`backend/apps/geocoding/client.py`).
4. `geocode_search()` checks `LocMemCache` (24h TTL); on a miss, it calls TomTom Search API server-side using `TOMTOM_API_KEY`.
5. `format_disambiguated_label()` expands abbreviated US state names and appends country labels (`"China, ME"` $\rightarrow$ `"China, Maine, USA"`).
6. React renders dropdown choices with country badges and stores `{ label, lat, lng, country }` when clicked.

---

## 2. Trip Analysis Flow (`POST /api/routes/analyze/`)
1. Submitting `TripForm.jsx` runs client-side validation (non-empty distinct endpoints, departure within `[now - 1h, now + 15d]`, load weight `0..200,000 lbs`, interval `10 | 25 | 50`).
2. `App.jsx` (`handleAnalyze`) **immediately clears** any previous `analysis`, `selectedRouteId`, `focusedCheckpoint`, `sliderHour`, and `isPlaying` so stale results never remain if the new request fails.
3. `RouteAnalyzeView` (`backend/apps/routing/views.py`) validates inputs via `RouteAnalyzeRequestSerializer`, resolves string-only locations if needed, verifies endpoints are $\ge 0.5$ miles apart, and calls `analyze_trip()` (`backend/apps/routing/services/analyzer.py`).
4. **Verified Truck Routing (`providers/selector.py`):**
   - Calls `fetch_tomtom_truck_routes()` (`travelMode=truck`, `maxAlternatives=2`, `sectionType=travelMode`, without passing cargo `load_weight_lbs` as gross vehicle weight).
   - `validate_tomtom_truck_sections()` rejects any route with non-`"truck"` sections (e.g., `"other"`).
   - If TomTom fails or yields `< 3` verified routes and `HERE_API_KEY` is configured, `fetch_here_truck_routes()` (`transportMode=truck`, `alternatives=2`) runs as fallback, decoding Flexible Polylines (`flexpolyline.py`) and extracting `spans` timing anchors.
   - `deduplicate_routes()` removes overlapping corridors without inventing routes or falling back to passenger-car routes.
5. **Checkpoints & Corridor Grid (`checkpoints.py` & `heatmap.py`):**
   - `generate_checkpoints()` samples each route every `10`, `25`, or `50` miles, aligns polyline Haversine distances to authoritative road distance, interpolates piecewise ETAs from maneuver anchors, and assigns Voronoi `segment_miles`.
   - `build_corridor_grid()` snaps route vertices onto an adaptive spatial grid (`<= 140` unique points) for the `0–48h` visual heatmap.
6. **Batched Weather & ETA Alignment (`weather.py`):**
   - Unique checkpoint and grid coordinates are deduplicated and fetched from Open-Meteo in `GET` batches of `40` (`wind_speed_10m`, `wind_gusts_10m`, `rain`, `showers`, `snowfall`, `weather_code`).
   - `align_weather_to_eta()` linearly interpolates instantaneous `wind_speed_10m` and aligns preceding-hour `rain`, `showers`, and `snowfall` to the arrival hour bucket, flagging out-of-horizon ETAs as `forecast_available: false`.
7. **Risk, Safety Gates & Ranking (`risk_engine.py` & `ranking.py`):**
   - `evaluate_checkpoint_risk()` sums `rain + showers` (only when both are present), keeps `snowfall` separate, applies cargo-weight wind overrides (`>30,000 lb` at `45–54 mph` $\rightarrow$ `No Travel`; `>40,000 lb` at `35–44 mph` $\rightarrow$ `Severe`), and marks missing data as `Unknown`.
   - `summarize_route_risk()` separates `no_travel_miles` and `unknown_miles` from all other buckets.
   - `rank_routes()` enforces `is_safe_eligible = (no_travel_miles == 0 and unknown_miles == 0)` and ranks eligible routes by `(severe_miles, high_miles, average_risk_score, duration_seconds)`.
8. **Heatmap Matrix & Map Render (`heatmap.py` & `StormMap.jsx`):**
   - `build_heatmap_matrix()` computes `0..48h` departure-relative intensities (`0.00..1.00`, `None` for `Unknown`).
   - `StormMap.jsx` renders GeoJSON routes, color-coded checkpoint circles, click popups, and updates only `corridor-heatmap` and `corridor-unknown` sources when the user scrubs `HeatmapSlider.jsx`.
