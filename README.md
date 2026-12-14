# StormHaul

An intelligent weather-aware truck routing platform built with **React (JavaScript + JSX + Vite)** and **Django 5.2 LTS (Django REST Framework)** that helps truck drivers evaluate route weather risk, load-weight rules, and travel time.

> **Current Implementation Status:** **Phase 4 Complete** (Interactive MapLibre GL JS Map, 0–48h Weather Heatmap Slider, TomTom Autocomplete, Route Comparison Cards, Checkpoint Popups, and Safety Gate Warnings). Final end-to-end polish, interview prep docs, and deployment are scheduled in Phase 5.

---

## Implemented Features (Phases 1–3)

- **Django 5.2 LTS + DRF Backend (`backend/`):**
  - `GET /api/health/` — readiness status and provider configuration flags.
  - `GET /api/geocode/` — TomTom Search autocomplete proxy with 24h `LocMemCache` (keys stay server-side).
  - `POST /api/routes/analyze/` — TomTom primary truck routing (`travelMode=truck`, `sectionType=travelMode` validation) + HERE Routing API v8 truck fallback, route deduplication, `10/25/50` mile checkpoints, Open-Meteo multi-coordinate `GET` forecasts (`rain + showers` + separate `snowfall` + interpolated `wind_speed_10m`), exact risk/load rules, `No Travel` / `Unknown` safety gates, and separate `0–48h` corridor heatmap matrix.
- **React + JavaScript + Vite + Tailwind Frontend (`frontend/`):**
  - Location autocomplete inputs (`LocationInput.jsx`) querying `GET /api/geocode/`.
  - Trip configuration form (`TripForm.jsx`) with validation for origin/destination, departure time, cargo load weight (lbs), and `10 / 25 / 50` mile intervals.
  - Ranked route comparison cards (`RouteList.jsx`), `No Travel` / `Unknown` safety banners (`SafetyBanner.jsx`), and checkpoint breakdown table (`CheckpointDrawer.jsx`).
  - Interactive MapLibre GL JS WebGL map (`StormMap.jsx`) displaying routes, color-coded checkpoints, interactive popups, and the `0–48h` corridor heatmap slider (`HeatmapSlider.jsx`) with Play/Pause animation and `Unknown` separation.

---

## Tech Stack

- **Backend:** Python 3.13, Django 5.2 LTS, Django REST Framework, `httpx`, `django-cors-headers`, `python-dotenv`, `pytest`, `pytest-django`
- **Frontend:** React 19, JavaScript (JSX), Vite, Tailwind CSS, MapLibre GL JS, Lucide Icons, Vitest, React Testing Library

---

## Local Setup & Run Instructions

### 1. Backend Setup (`backend/`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py runserver
```

Verify health endpoint:
- Open `http://127.0.0.1:8000/api/health/`

Run backend tests:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### 2. Frontend Setup (`frontend/`)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173` in your browser to see the live React-to-Django health check.

Run frontend tests & production build:
```powershell
cd frontend
npm test
npm run build
```

---

## Environment Variables & Security

- `backend/.env` (ignored by Git): holds `DJANGO_SECRET_KEY`, `TOMTOM_API_KEY`, and `HERE_API_KEY`. Never commit `.env` or expose backend keys to the frontend.
- `frontend/.env` (ignored by Git): holds public client-side config such as `VITE_API_BASE_URL`.
