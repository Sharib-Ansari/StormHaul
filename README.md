# StormHaul

An intelligent weather-aware truck routing platform built with **React (JavaScript + JSX + Vite)** and **Django 5.2 LTS (Django REST Framework)** that helps truck drivers evaluate route weather risk, load-weight rules, and travel time.

> **Current Implementation Status:** **Phase 5 Complete** — Ready for Spotter Full Stack Assessment submission, local production verification, and zero-budget deployment.

---

## Implemented Features (Phases 1–5)

- **Django 5.2 LTS + DRF Backend (`backend/`):**
  - `GET /api/health/` — readiness status and provider configuration flags.
  - `GET /api/geocode/` — TomTom Search autocomplete proxy with 24h `LocMemCache` and state/country disambiguation (`"China, ME"` $\rightarrow$ `"China, Maine, USA"`).
  - `POST /api/routes/analyze/` — TomTom primary truck routing (`travelMode=truck`, `sectionType=travelMode` validation) + HERE Routing API v8 truck fallback (`transportMode=truck`), route deduplication, `10/25/50` mile checkpoints with piecewise ETAs, Open-Meteo multi-coordinate `GET` forecasts (`rain + showers` + separate `snowfall` + interpolated `wind_speed_10m`), exact risk/load rules, `No Travel` / `Unknown` safety gates, clear error codes (`NO_ROUTE_FOUND`, auth, coverage), and separate `0–48h` corridor heatmap matrix.
- **React + JavaScript + Vite + Tailwind Frontend (`frontend/`):**
  - Location autocomplete (`LocationInput.jsx`) with country badges and coordinate verification.
  - Trip form (`TripForm.jsx`) with validation for origin/destination, departure time, cargo load weight (`lbs`), and `10 / 25 / 50` mile sampling.
  - Ranked route comparison cards (`RouteList.jsx`), `No Travel` / `Unknown` safety banners (`SafetyBanner.jsx`), and checkpoint breakdown table (`CheckpointDrawer.jsx`).
  - Interactive MapLibre GL JS WebGL map (`StormMap.jsx`) displaying routes, color-coded checkpoints, escaped HTML popups, `0–48h` heatmap slider (`HeatmapSlider.jsx`) with Play/Pause and separate `Unknown` cells, and immediate clearing of stale results on failed requests.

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
- `frontend/.env` (ignored by Git): holds public client-side config such as `VITE_API_BASE_URL` and optional `VITE_CARTO_API_KEY`.

---

## Zero-Budget Deployment Guide (₹0, No Credit Card Required)

| Tier | Recommended Provider | Free Terms & Caveats |
| :--- | :--- | :--- |
| **Frontend (Static SPA)** | **Cloudflare Pages** (Free) or **Vercel** (Hobby, non-commercial) | ₹0, **no credit card required**, no automatic overage charges. Cloudflare Pages provides unlimited static bandwidth (500 builds/month, 25 MiB/file max). |
| **Backend (Django + Gunicorn)** | **Render** (Free Web Service) | ₹0, **no credit card required**, 750 free instance hours/month, unrestricted outbound HTTP to TomTom/HERE/Open-Meteo. **Caveat:** spins down after 15 minutes of inactivity (~30–60s cold start on wake). |

### Backend Deploy (`Render`)
1. Root Directory: `backend`
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 60` (matches `backend/Procfile`; `--workers 1` preserves shared `LocMemCache`).
4. Environment Variables:
   - `DJANGO_SECRET_KEY`: Generate a strong $\ge 50$-char random key locally (never commit or share it):
     ```powershell
     python -c "import secrets; print(secrets.token_urlsafe(50))"
     ```
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS=<your-render-domain>.onrender.com`
   - `CORS_ALLOWED_ORIGINS=https://<your-frontend-domain>`
   - `TOMTOM_API_KEY` (and optional `HERE_API_KEY`)
5. Post-Deploy Security Notes:
   - When `DJANGO_DEBUG=False`, `settings.py` enables `SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE=True`, and `CSRF_COOKIE_SECURE=True`, while keeping `SECURE_SSL_REDIRECT=False` (handled by Render's HTTPS edge proxy—verify `http://` redirects to `https://` cleanly) and `SECURE_HSTS_SECONDS=0` initially.
   - Because DRF uses `DEFAULT_AUTHENTICATION_CLASSES = []` (stateless API, no `SessionAuthentication`), `CSRF_TRUSTED_ORIGINS` is not required for the existing endpoints.

### Frontend Deploy (`Cloudflare Pages` or `Vercel Hobby`)
1. Root Directory: `frontend`
2. Build Command: `npm run build`
3. Output Directory: `dist`
4. Environment Variables: `VITE_API_BASE_URL=https://<your-render-domain>.onrender.com` (and optional `VITE_CARTO_API_KEY`).

---

## Known Limitations
- **Generic Truck Routing:** Without gross vehicle weight, height, width, length, and axle weight, generic `travelMode=truck` / `transportMode=truck` routing cannot verify physical bridge clearances or weight-restricted structures.
- **Open-Meteo Free Tier:** Non-commercial use only; requires visible **CC BY 4.0** attribution (displayed in `AttributionFooter.jsx`).

---

## Documentation Index
- [Architecture Overview](docs/ARCHITECTURE.md)
- [End-to-End Project Flow](docs/PROJECT_FLOW.md)
- [Algorithms & Worked Examples](docs/ALGORITHMS.md)
- [REST API Reference](docs/API_REFERENCE.md)
- [5–10 Minute Loom Demo Guide](docs/DEMO_GUIDE.md)
- [Technical Interview Preparation](docs/INTERVIEW_PREPARATION.md)
