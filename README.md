# AI-Based Disaster Intelligence and Rescue Coordination System

A full-stack, role-secured disaster intelligence and rescue coordination platform built with **React + Vite + Tailwind CSS + Leaflet/OpenStreetMap** on the frontend and **Python FastAPI + WebSockets + SQLAlchemy 2 + Alembic + PostgreSQL + Scikit-learn** on the backend.

---

## Implemented Modules
- **Authentication & RBAC (Phases 2–4):** Argon2 password hashing, HS256 JWT with `token_version` revocation, `HttpOnly` cookies, double-submit CSRF protection, refresh-token rotation with reuse detection, strict 4-role RBAC (`ADMIN`, `OFFICER`, `RESCUE_MEMBER`, `CITIZEN`), IDOR ownership checks, security response headers, and auth rate limiting.
- **Normalized Database & Operations API (Phases 5–6):** PostgreSQL schema managed via Alembic migrations `20261218_0001` through `20261221_0006` (`users`, `refresh_tokens`, `locations`, `disaster_events`, `sos_requests`, `priority_assessments`, `rescue_teams`, `rescue_assignments`, `status_history`, `notifications`, `offline_messages`).
- **Disaster Intelligence & ML Pipeline (Phase 7):** Real GDACS multi-hazard catalog (`1,815` cleaned rows, verified SHA-256 raw snapshot), leakage audit, Logistic Regression vs Decision Tree vs Random Forest comparison (`scikit-learn 1.6.1`). Selected model: **Logistic Regression** (held-out test accuracy `0.8678`, macro F1 `0.7394`, macro ROC-AUC `0.9454`, status: `OFFLINE_EVALUATED_PENDING_INDEPENDENT_FIELD_TESTING`).
- **Explainable Emergency Prioritization Engine (Phase 8):** 7 weighted factors (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), rule-based fallback, officer override with mandatory reason audit, and FIFO scheduling benchmark (`avg_critical_rank`: `7.5` FIFO → `1.5` Proposed).
- **Interactive GIS Disaster Map & Rescue Coordination (`/map`, `/teams`, `/teams/:teamId`, `/assignments`, `/assignments/history`):** Priority-colored Leaflet markers (no citizen PII), offline sector grid basemap, rescue team CRUD with skills/equipment/live GPS, Haversine + capability-based advisory team recommendations (**never auto-assigns**), and guarded assignment lifecycles.
- **Real-Time Notifications (`WS /api/v1/notifications/ws`):** Authenticated per-user WebSocket hub with short-window deduplication, bell notification center, read/unread tracking, and automatic reconnect backoff.
- **Offline Communication Simulation (`/offline-sim`):** Software-level persistent `localStorage` queue with retry tracking, backend idempotency deduplication (`offline_messages`), and network drop/recovery simulation. *(No physical LoRa/ESP32 hardware radio is attached or claimed.)*
- **Operational Analytics Dashboard (`/analytics`):** 10 KPIs and 6 charts computed directly from database records, date/category/priority/status filters, and sanitized CSV export (no citizen PII).

---

## Documentation
- [Final Project Report (28 Sections + Mermaid Diagrams)](docs/FINAL_PROJECT_REPORT.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Installation, Execution & User Guide](docs/INSTALLATION_AND_USER_GUIDE.md)
- [Testing & Security Audit Report](docs/TESTING_AND_SECURITY_REPORT.md)
- [Presentation PPT Outline](docs/PRESENTATION_PPT_OUTLINE.md)
- [System Evaluation Report (Measured Metrics)](backend/data/reports/system_evaluation_report.md)

---

## Quick Start (Docker Compose)
```powershell
Copy-Item .env.example .env
# Generate a strong JWT_SECRET_KEY (>= 32 chars) and set it in .env:
python -c "import secrets; print(secrets.token_hex(32))"

docker compose up --build -d
docker compose exec backend alembic upgrade head
```
- Frontend: `http://localhost:5173`
- Backend API / Swagger: `http://localhost:8000` / `http://localhost:8000/docs`
- Stop: `docker compose down`

## Local Development Commands
```powershell
# 1. Install dependencies
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm --prefix frontend install

# 2. Configure environment variables
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
# Set JWT_SECRET_KEY in backend\.env

# 3. Run database migrations (requires running PostgreSQL)
backend\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head

# 4. Run backend (Terminal 1) and frontend (Terminal 2)
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
npm --prefix frontend run dev
```

## Verification & Testing Commands
```powershell
# Backend test suite
backend\.venv\Scripts\python.exe -m pytest -v backend\tests

# Verify Alembic PostgreSQL DDL offline
backend\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head --sql

# Frontend tests & production build
npm --prefix frontend test -- --run
npm --prefix frontend run build

# Reproducible system evaluation
backend\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.intelligence.eval_suite import run_system_evaluation; run_system_evaluation()"
```

*(Note: `frontend/package.json` uses `@rollup/wasm-node` via npm `overrides` for compatibility with Windows Application Control policies.)*
