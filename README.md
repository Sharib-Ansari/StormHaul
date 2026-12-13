# StormHaul

An intelligent weather-aware truck routing platform built with **React (JavaScript + JSX + Vite)** and **Django 5.2 LTS (Django REST Framework)** that helps truck drivers evaluate route weather risk, load-weight rules, and travel time.

> **Current Implementation Status:** **Phase 1 Complete** (Project Scaffolding, Health Check Endpoint, and Frontend/Backend Connectivity). Core routing, weather, risk, and heatmap modules are scheduled in Phases 2–5.

---

## Implemented Features (Phase 1)

- **Django 5.2 LTS + DRF Backend (`backend/`):**
  - Environment-driven configuration using `.env` (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`).
  - `GET /api/health/` returning runtime version info and non-sensitive provider configuration flags (never exposing raw API keys).
  - CORS configured via `django-cors-headers` for local React development.
- **React + JavaScript + Vite + Tailwind Frontend (`frontend/`):**
  - Fetch helper (`src/api/client.js`) reading `VITE_API_BASE_URL`.
  - Live Health Check status view (`src/App.jsx`) displaying Django/Python versions and provider readiness.

---

## Tech Stack

- **Backend:** Python 3.13, Django 5.2 LTS, Django REST Framework, `django-cors-headers`, `python-dotenv`, `pytest`, `pytest-django`
- **Frontend:** React 19, JavaScript (JSX), Vite, Tailwind CSS, Vitest, React Testing Library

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
