# Installation, Execution & User Guide

## 1. Prerequisites
- Python `3.13+`
- Node.js `20+` and npm
- PostgreSQL `16+` (local service or Docker Desktop)

## 2. Environment Variable Setup
Copy the example environment files and generate a strong random `JWT_SECRET_KEY` (>= 32 characters):

```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the generated key into `JWT_SECRET_KEY` in both `.env` (for Docker) and `backend\.env` (for local runs). Never commit `.env` files.

## 3. Option A — Docker Compose Deployment
```powershell
docker compose up --build -d
docker compose exec backend alembic upgrade head
```
- Backend API: `http://localhost:8000` (Swagger: `http://localhost:8000/docs`)
- Frontend UI: `http://localhost:5173`
- Stop containers:
```powershell
docker compose down
```

## 4. Option B — Local Development Setup

### Install dependencies
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm --prefix frontend install
```

### Run database migrations (PostgreSQL running)
```powershell
backend\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
```

### Start backend and frontend
```powershell
# Terminal 1 (Backend)
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend)
npm --prefix frontend run dev
```

## 5. Running Tests & Evaluation
```powershell
# Backend tests
backend\.venv\Scripts\python.exe -m pytest -v backend\tests

# Alembic PostgreSQL DDL check (offline SQL)
backend\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head --sql

# Frontend tests & production build
npm --prefix frontend test -- --run
npm --prefix frontend run build

# Reproducible system evaluation script
backend\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.intelligence.eval_suite import run_system_evaluation; run_system_evaluation()"
```

## 6. Role-Based User Guide
- **CITIZEN (`/citizen`, `/map`, `/offline-sim`):** Register/login, submit SOS distress requests, track personal request status, view own SOS and verified disasters on the GIS map (no team locations), receive live notifications, and test the software-level offline queue.
- **OFFICER (`/officer`, `/map`, `/teams`, `/assignments`, `/assignments/history`, `/analytics`, `/offline-sim`):** Verify disaster reports, inspect AI-assisted prioritized SOS queues (with mandatory-reason override), view GIS markers without citizen PII, request advisory rescue team recommendations, explicitly approve team dispatch, monitor mission lifecycles, and inspect/export real-DB analytics.
- **RESCUE_MEMBER (`/rescue`, `/map`, `/teams`, `/assignments`, `/assignments/history`, `/offline-sim`):** View assigned missions, update team GPS coordinates & availability, accept missions, advance execution status (`IN_PROGRESS`, `ON_SITE`), submit completion reports, or cancel with a mandatory reason.
- **ADMIN (`/admin`, plus Officer coordination routes):** Manage user accounts, staff roles, activation states, and monitor all system modules.
