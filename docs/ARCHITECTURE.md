# StormHaul Architecture (Phase 1 Baseline)

## 1. Architectural Pattern: React SPA + Django Backend-for-Frontend (BFF)

StormHaul separates the user interface (**React + JavaScript + Vite**) from data fetching and business rules (**Django 5.2 LTS + Django REST Framework**):

```text
+-----------------------------------+          HTTP / JSON (CORS)         +-------------------------------------+
|   React Frontend (localhost:5173) |  ------------------------------->   |   Django REST API (localhost:8000)  |
|   - src/api/client.ts             |  <-------------------------------   |   - config/settings.py (CORS, env)  |
|   - src/App.tsx                   |     GET /api/health/ (200 OK)       |   - apps/routing/views.py           |
+-----------------------------------+                                     +-------------------------------------+
```

### Why Use a BFF Architecture?
1. **API Key Security:** Secret keys (`TOMTOM_API_KEY`, `HERE_API_KEY`) stay exclusively on the Django server (`backend/.env`). Browser JavaScript never sees them.
2. **Testability:** Business logic (risk thresholds, load-weight overrides, route ranking) lives in deterministic Python modules tested independently of the UI.
3. **Stateless Caching:** Django uses `LocMemCache` for short-lived API response caching without needing an external database or Redis server.

---

## 2. Phase 1 Module Responsibilities

| File | Responsibility |
| :--- | :--- |
| `backend/config/settings.py` | Loads `.env`, enforces `SECRET_KEY` when `DEBUG=False`, configures CORS, DRF throttling, and `LocMemCache`. |
| `backend/config/urls.py` | Routes `/api/*` requests to `apps.routing.urls`. |
| `backend/apps/routing/views.py` | Implements `HealthCheckView` (`GET /api/health/`), returning status metadata and boolean `configured` flags for providers. |
| `frontend/src/api/client.js` | Reads `VITE_API_BASE_URL` and executes `fetch()` calls with `AbortSignal` support. |
| `frontend/src/App.jsx` | Manages `loading` / `connected` / `error` UI states using React hooks (`useState`, `useEffect`) and renders live backend health details. |

---

## 3. Security & Configuration Notes
- **CORS:** `django-cors-headers` explicitly restricts browser cross-origin access to `CORS_ALLOWED_ORIGINS` (defaulting to `http://localhost:5173` and `http://127.0.0.1:5173` in local development).
- **Generic Truck Routing Scope (Planned Phases 2–3):** Generic commercial routing profiles (`travelMode=truck` / `transportMode=truck`) honor standard commercial road classifications, while the assessment's `load_weight_lbs` is applied solely to weather/load risk thresholds. Without gross vehicle weight, height, width, length, and axle weight inputs, generic truck routing cannot verify bridge clearances or weight-restricted structures.
