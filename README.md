# AI-Based Disaster Intelligence and Rescue Coordination System

A modular full-stack platform built with **React + Vite + Tailwind CSS** on the frontend and **Python FastAPI + SQLAlchemy + Pydantic + PostgreSQL** on the backend.

> **Current Stage:** Phase 1 — Production Project Foundation (Separate frontend/backend architecture, environment configuration, PostgreSQL + SQLAlchemy session layer, Pydantic validation, and live health-check API).

---

## Project Structure

```text
AI-Disaster-Rescue/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── endpoints/
│   │   │       │   └── health.py      # /api/v1/health and /api/v1/health/ready
│   │   │       └── router.py          # Versioned API router
│   │   ├── core/
│   │   │   └── config.py              # Pydantic Settings & env validation
│   │   ├── db/
│   │   │   ├── base.py                # SQLAlchemy DeclarativeBase & naming conventions
│   │   │   └── session.py             # SQLAlchemy engine, SessionLocal, get_db, health probe
│   │   ├── schemas/
│   │   │   └── health.py              # Pydantic response schemas
│   │   └── main.py                    # FastAPI app factory & CORS middleware
│   ├── tests/
│   │   ├── conftest.py                # Pytest fixtures
│   │   └── test_health.py             # Health & DB connectivity tests
│   ├── .env.example                   # Backend environment variable template
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   └── StatusBadge.jsx        # Reusable status badge UI
│   │   ├── config/
│   │   │   └── env.js                 # Vite environment variable reader
│   │   ├── services/
│   │   │   └── apiClient.js           # Backend HTTP client
│   │   ├── App.jsx                    # Foundation status dashboard
│   │   ├── index.css                  # Tailwind CSS entry
│   │   └── main.jsx                   # React root mount
│   ├── .env.example                   # Frontend environment variable template
│   ├── Dockerfile
│   ├── index.html
│   ├── package.json
│   └── vite.config.js                 # Vite + Tailwind + dev API proxy config
├── .env.example                       # Root environment template for Docker Compose
├── .gitignore
├── docker-compose.yml                 # PostgreSQL + FastAPI + Vite services
└── README.md
```

---

## Prerequisites

- **Python** `3.11+` (verified on Python `3.13`)
- **Node.js** `20+` and **npm** `10+`
- **PostgreSQL** `15+` (local PostgreSQL installation **or** Docker Desktop)

---

## Setup & Installation (Step-by-Step)

### 1. Database Setup (PostgreSQL)

Choose either **Option A (Local PostgreSQL)** or **Option B (Docker Compose)**:

- **Option A: Local PostgreSQL**
  1. Ensure PostgreSQL is installed and running on port `5432`.
  2. Create the database and user matching your `.env` values:
     ```sql
     CREATE USER disaster_admin WITH PASSWORD 'change_me_local_password';
     CREATE DATABASE disaster_rescue OWNER disaster_admin;
     ```

- **Option B: Docker Compose (starts PostgreSQL, backend, and frontend together)**
  ```bash
  cp .env.example .env
  docker compose up --build
  ```

---

### 2. Backend Setup (`backend/`)

1. Navigate to the backend folder:
   ```powershell
   cd backend
   ```
   *Creates an isolated working directory for Python dependencies and backend configuration.*

2. Create a virtual environment:
   ```powershell
   python -m venv .venv
   ```
   *Isolates project Python packages from your global Python installation.*

3. Activate the virtual environment (Windows PowerShell):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `source .venv/bin/activate`)*
   *Ensures `python`, `pip`, `uvicorn`, and `pytest` resolve inside `.venv`.*

4. Install Python dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
   *Installs FastAPI, Uvicorn, SQLAlchemy, pg8000 (pure-Python PostgreSQL driver), Pydantic Settings, Pytest, and HTTPX.*

5. Configure backend environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Update `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST`, and `POSTGRES_PORT` in `backend/.env` to match your PostgreSQL server.

6. Start the FastAPI development server:
   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   - API Root: `http://127.0.0.1:8000/`
   - Health Endpoint: `http://127.0.0.1:8000/api/v1/health`
   - Readiness Endpoint: `http://127.0.0.1:8000/api/v1/health/ready`
   - Interactive Swagger Docs: `http://127.0.0.1:8000/docs`

7. Run backend tests:
   ```powershell
   pytest -v
   ```

---

### 3. Frontend Setup (`frontend/`)

1. Open a new terminal and navigate to the frontend folder:
   ```powershell
   cd frontend
   ```

2. Install Node.js dependencies:
   ```powershell
   npm install
   ```
   *Installs React, Vite, Tailwind CSS, and the Vite Tailwind plugin.*

3. Configure frontend environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```

3. **Start the Vite development server:**
   ```powershell
   npm run dev
   ```
   - Frontend URL: `http://localhost:5173`
   - Note: `frontend/package.json` uses `@rollup/wasm-node` via npm `overrides` so Vite builds cleanly even on Windows systems with Application Control / Smart App Control policies that block unsigned native `.node` binaries.

5. Build the production frontend bundle (verification):
   ```powershell
   npm run build
   ```
