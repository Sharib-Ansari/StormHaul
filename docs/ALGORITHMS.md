# StormHaul Domain Algorithms (`Phase 2`)

This document explains the core mathematical and decision-making algorithms implemented in `backend/apps/routing/services/`.

---

## 1. Haversine Distance & Checkpoint Generation (`checkpoints.py`)

### Why We Cannot Sample Raw Polyline Vertices Directly
Routing APIs return polylines whose vertices are spaced irregularly—tightly around highway curves and sparsely along straight stretches. Sampling weather at raw vertices would bias risk toward curvy urban roads.

### Step-by-Step Checkpoint Resampling
1. **Cumulative Haversine Curve:** Walk consecutive `(lat, lng)` pairs and sum the great-circle surface distance using Earth's mean radius ($R = 3958.7613\text{ miles}$), yielding `geo_total_miles`.
2. **Uniform Mile Markers (Authoritative Road Alignment):** Place checkpoints at `0.0`, `interval`, `2 * interval`, ..., up to `route_total_miles` (where `route_total_miles` uses the routing provider's authoritative road distance when supplied, or `geo_total_miles` otherwise), with `interval` $\in \{10, 25, 50\}$ miles.
3. **Coordinate Interpolation & Proportional Scaling:** Because simplified polylines slightly underestimate curved road distance (`geo_total_miles <= route_total_miles`), each road mile marker is mapped onto the Haversine curve via `geo_target = mile_marker * (geo_total_miles / route_total_miles)`. `bisect_right` locates the containing polyline segment and linearly interpolates `(lat, lng)`, guaranteeing that mile `0.0` maps to the exact origin and `route_total_miles` maps to the exact destination.

### Worked Example — Voronoi Mile Attribution
Suppose a **60-mile** route uses a **25-mile** interval. Checkpoints sit at `0.0`, `25.0`, `50.0`, and `60.0`:

| Checkpoint | Mile Marker | Voronoi Ownership Window | `segment_miles` |
| :--- | :--- | :--- | :--- |
| `#0` (Origin) | `0.0` | `[0.0, 12.5]` | `12.5 mi` |
| `#1` | `25.0` | `[12.5, 37.5]` | `25.0 mi` |
| `#2` | `50.0` | `[37.5, 55.0]` | `17.5 mi` |
| `#3` (Destination) | `60.0` | `[55.0, 60.0]` | `5.0 mi` |
| **Total** | | | **`60.0 mi` (exact)** |

---

## 2. Piecewise ETA Interpolation (`checkpoints.py`)

If the routing provider returns intermediate `(distance_miles, elapsed_seconds)` maneuver anchors, we interpolate **piecewise linearly** between the two anchors bracketing each checkpoint.

### Worked Example
Suppose a 60-mile route takes `4,800s` (`80 min`):
- Miles `0 -> 10` (urban): `0s -> 1,800s` (`30 min`, `20 mph`)
- Miles `10 -> 60` (interstate): `1,800s -> 4,800s` (`50 min`, `60 mph`)

For a checkpoint at **mile 35**:
$$\text{fraction} = \frac{35 - 10}{60 - 10} = 0.5, \quad \text{elapsed} = 1800 + 0.5 \times (4800 - 1800) = 3300\text{s (55 min)}$$

If no maneuver anchors exist, it falls back to proportional scaling: `total_duration * (mile_marker / total_miles)`.

---

## 3. Weather Risk & Load-Weight Engine (`risk_engine.py`)

### Exact Threshold Table

| Condition | Low (`0`) | Moderate (`1`) | High (`2`) | Severe (`3`) | No Travel (`4`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Wind (`wind_speed_10m`, mph)** | `< 25` | `25 to <35` | `35 to <45` | `45 to <55` | `>= 55` |
| **Liquid Rain (`rain + showers`, in/hr)** | `< 0.10` | `0.10 to <0.25` | `0.25 to <0.50` | `0.50 to <=1.00` | `> 1.00` |
| **Snow (`snowfall`, in/hr)** | `< 0.5` | `0.5 to <1.0` | `1.0 to <2.0` | `2.0 to <=3.0` | `> 3.0` |

### Cargo Weight Rules (`load_weight_lbs`)
- `wind >= 55 mph` $\rightarrow$ **No Travel** (any load)
- `45 <= wind < 55 mph` **and** `load_weight_lbs > 30,000` $\rightarrow$ **No Travel**
- `35 <= wind < 45 mph` **and** `load_weight_lbs > 40,000` $\rightarrow$ **Severe**

### Worked Example
- Forecast: `wind = 38 mph`, `rain = 0.15 in/hr`, `showers = 0.12 in/hr`, `snowfall = 0.0 in/hr`, `load = 42,000 lb`.
- Liquid rain = `0.15 + 0.12 = 0.27 in/hr` $\rightarrow$ **High (`2`)**.
- Base wind `38 mph` $\rightarrow$ **High (`2`)**, escalated by `load > 40,000 lb` $\rightarrow$ **Severe (`3`)**.
- Snow `0.0 in/hr` $\rightarrow$ **Low (`0`)**.
- Combined checkpoint risk = `max(3, 2, 0)` = **Severe (`3`)**, `dominant_factor = "wind+load"`.

### Unknown Forecast Handling
If forecast data is missing (`None` for wind, rain, showers, or snowfall) or outside the forecast horizon, missing measurements are **never** silently treated as `0.0` (while explicit `0.0` remains valid). The checkpoint is classified as **`Unknown`** (`score = None`, `heatmap_intensity = None`), and its `segment_miles` accumulate into `unknown_miles`—strictly separate from `no_travel_miles` and `low_miles`.

---

## 4. Safety Gate & Route Ranking (`ranking.py`)

### Eligibility Gate
A route is eligible for recommendation **only** if:
```python
is_safe_eligible = (no_travel_miles == 0 and unknown_miles == 0)
```

### Lexicographical Tie-Breaking Among Eligible Routes
Eligible routes are sorted ascending by `(severe_miles, high_miles, average_risk_score, duration_seconds)`:
1. **Fewest Severe miles**
2. **Fewest High miles**
3. **Lowest distance-weighted average risk score**
4. **Shortest travel time**

### When Zero Routes Pass the Gate
- `recommended_route_id = None` (never recommends an unsafe or unverified route).
- Sets `NO_SAFE_ROUTE` when all routes contain `No Travel` segments, or `INSUFFICIENT_FORECAST_COVERAGE` when forecast coverage is incomplete.
