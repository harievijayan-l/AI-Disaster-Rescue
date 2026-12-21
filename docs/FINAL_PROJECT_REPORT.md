# AI-Based Disaster Intelligence and Rescue Coordination System — Final Project Report

## 1. Abstract
This project presents a full-stack, role-secured **AI-Based Disaster Intelligence and Rescue Coordination System** built with React, Vite, Tailwind CSS, Leaflet/OpenStreetMap, Python FastAPI, WebSockets, SQLAlchemy 2, Alembic, PostgreSQL, and Scikit-learn. It replaces ad-hoc FIFO emergency triage with an explainable, human-in-the-loop prioritization engine backed by a leakage-audited Logistic Regression classifier trained on the GDACS multi-hazard catalog (1,815 cleaned events). The system integrates an interactive GIS disaster map, rescue team management, advisory team recommendations, officer-approved mission tracking, authenticated real-time WebSocket notifications, a software-level offline store-and-forward queue simulation, and a real-database analytics dashboard.

## 2. Introduction
Natural and man-made disasters overwhelm manual emergency dispatch workflows when incoming citizen SOS requests arrive faster than responders can assess severity, check unit capabilities, and coordinate field progress. Combining structured geospatial reporting, machine-learning severity estimation, transparent scoring rules, and strict role-based security enables faster, more accountable life-safety coordination while keeping human officers firmly in command.

## 3. Problem Statement
Conventional disaster response portals frequently suffer from:
1. First-In-First-Out (FIFO) request queues that delay critical life-threatening emergencies behind earlier non-urgent inquiries.
2. Opaque AI predictions without explanations or safe fallbacks when fields are missing.
3. Manual resource selection lacking distance, specialization, equipment, and workload awareness.
4. Weak security controls (exposed citizen PII on maps, missing IDOR checks, unauthenticated sockets).
5. Fabricated or disconnected analytics rather than metrics computed directly from operational records.

## 4. Existing System
Traditional systems rely on phone dispatch logs, spreadsheets, static maps, and chronological ticketing queues. These lack automated priority ranking, duplicate-assignment safeguards, structured audit trails, and role-scoped visibility for citizens, field teams, officers, and administrators.

## 5. Proposed System
The proposed system provides four strictly isolated RBAC dashboards (`ADMIN`, `OFFICER`, `RESCUE_MEMBER`, `CITIZEN`) backed by a normalized PostgreSQL schema, Alembic migrations (`0001`–`0006`), a Scikit-learn ML severity pipeline, an explainable 7-factor prioritization engine with officer override, a privacy-safe Leaflet GIS map, advisory Haversine + capability-based team recommendations, lifecycle-guarded mission assignments, authenticated WebSocket notifications, a software-level offline message queue simulation, and real-DB analytics with sanitized CSV export.

## 6. Objectives
1. Implement production-structured authentication (Argon2, JWT, HttpOnly cookies, CSRF, refresh rotation) and RBAC with IDOR protection.
2. Analyze a real, documented multi-hazard dataset (GDACS) without data fabrication or target leakage.
3. Train and compare Logistic Regression, Decision Tree, and Random Forest models using stratified train/validation/test splits.
4. Deliver an explainable emergency prioritization engine with fallback rules, officer override auditing, and FIFO benchmarking.
5. Build an interactive GIS disaster map with priority color-coding, coordinate validation, offline grid mode, and citizen PII protection.
6. Provide rescue team management, advisory team recommendations, and conflict-free assignment tracking.
7. Integrate authenticated real-time WebSocket notifications, software-level offline queue simulation, and real-database analytics.
8. Package the platform with Docker Compose and comprehensive automated tests.

## 7. Literature Review
- **GDACS Multi-Hazard Alerting (UN OCHA & European Commission):** Standardized `GREEN`/`ORANGE`/`RED` hazard severity catalogs supporting global humanitarian coordination.
- **Explainable Decision Support in Emergency Management:** Combining statistical models with deterministic life-safety rules and mandatory human-in-the-loop oversight reduces blind-trust risks in high-stakes dispatch.
- **Geospatial Triage & Great-Circle Matching:** Haversine distance paired with capability constraints provides low-latency, interpretable candidate unit ranking when live road-routing APIs are unavailable.

## 8. System Requirements
- **Hardware (dev/demo):** Standard x64/ARM laptop, 8 GB RAM, 5 GB free disk.
- **Software:** Python 3.13+, Node.js 20+, PostgreSQL 16+ (or Docker Desktop), modern browser.
- **Key Python Packages:** `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `pg8000`, `pydantic`, `pydantic-settings`, `argon2-cffi`, `PyJWT`, `scikit-learn==1.6.1`, `pandas`, `numpy`, `pytest`.
- **Key Frontend Packages:** `react`, `react-router-dom`, `vite`, `tailwindcss`, `leaflet`, `lucide-react`, `vitest`.

## 9. System Architecture
```mermaid
flowchart LR
    subgraph Client["React + Vite + Tailwind + Leaflet"]
        UI["Role Dashboards, GIS Map, Teams, Assignments, Analytics, Offline Queue"]
    end
    subgraph API["FastAPI Backend"]
        MW["Security Headers + Rate Limit + JWT/CSRF Middleware"]
        REST["REST Endpoints (/api/v1/*)"]
        WS["Authenticated WebSocket Hub (/api/v1/notifications/ws)"]
        ML["Scikit-learn Pipeline + Explainable Priority Engine"]
        REC["Advisory Team Recommendation Engine"]
    end
    subgraph DB["PostgreSQL (SQLAlchemy 2 + Alembic 0001-0006)"]
        PG["Normalized Tables & Audit Constraints"]
    end
    UI <-->|"HTTP + HttpOnly JWT/CSRF"| MW
    MW --> REST
    UI <-->|"WS (Cookie/JWT)"| WS
    REST --> ML
    REST --> REC
    REST --> PG
    WS --> PG
```

## 10. Use Case Diagram
```mermaid
flowchart TD
    Citizen["Citizen"]
    Officer["Disaster Officer"]
    Rescue["Rescue Team Member"]
    Admin["Administrator"]

    UC1["Register / Login"]
    UC2["Submit SOS & Track Own Request"]
    UC3["Verify Disaster & Inspect GIS Map"]
    UC4["Review AI Priority & Override with Reason"]
    UC5["View Team Recommendations & Approve Dispatch"]
    UC6["Accept Mission, Update Progress & Complete"]
    UC7["View Real-DB Analytics & Export CSV"]
    UC8["Manage Users & Staff Roles"]

    Citizen --> UC1
    Citizen --> UC2
    Officer --> UC1
    Officer --> UC3
    Officer --> UC4
    Officer --> UC5
    Officer --> UC7
    Rescue --> UC1
    Rescue --> UC6
    Admin --> UC1
    Admin --> UC8
    Admin --> UC7
```

## 11. Activity Diagram (SOS to Completion)
```mermaid
flowchart TD
    A["Citizen submits SOS"] --> B["Persist SOS in DB"]
    B --> C["Run ML Severity + Explainable Priority Engine"]
    C --> D["Persist PriorityAssessment & Notify Officers via WS"]
    D --> E["Officer reviews SOS on GIS Map"]
    E --> F["Officer requests Team Recommendations"]
    F --> G["Officer explicitly approves & dispatches Team"]
    G --> H["Notify Rescue Team via WS"]
    H --> I["Team Accepts -> In Progress -> Completed"]
    I --> J["Release Team to AVAILABLE & Notify Citizen"]
    J --> K["Analytics Dashboard Reflects Updated Records"]
```

## 12. Sequence Diagram (Officer-Approved Dispatch)
```mermaid
sequenceDiagram
    participant C as Citizen
    participant API as FastAPI
    participant AI as PriorityEngine
    participant DB as PostgreSQL
    participant WS as NotificationHub
    participant O as Officer
    participant R as Rescue Team

    C->>API: POST /api/v1/sos
    API->>AI: evaluate_emergency_priority()
    AI-->>API: score, category, reasons, fallback_flag
    API->>DB: Save SOS + PriorityAssessment + Notification
    API->>WS: publish SOS_ALERT
    WS-->>O: Real-time alert
    O->>API: GET /api/v1/assignments/recommendations/{sos_id}
    API-->>O: Ranked teams (requires_officer_approval=true)
    O->>API: POST /api/v1/assignments
    API->>DB: Save RescueAssignment (ASSIGNED)
    API->>WS: publish ASSIGNMENT_UPDATE
    WS-->>R: Mission assigned notification
    R->>API: POST /accept -> PATCH /progress -> POST /complete
    API->>DB: Update statuses & release team
    API->>WS: publish RESCUE_COMPLETED
    WS-->>C: Rescue completed notification
```

## 13. ER Diagram
```mermaid
erDiagram
    users ||--o{ refresh_tokens : has
    users ||--o{ sos_requests : submits
    users ||--o{ rescue_teams : leads
    users ||--o{ notifications : receives
    users ||--o{ offline_messages : syncs
    locations ||--o{ disaster_events : hosts
    locations ||--o{ sos_requests : locates
    locations ||--o{ rescue_teams : stages
    disaster_events ||--o{ sos_requests : links
    sos_requests ||--o{ priority_assessments : evaluated_by
    sos_requests ||--o{ rescue_assignments : dispatched_for
    rescue_teams ||--o{ rescue_assignments : executes
    rescue_assignments ||--o{ status_history : audits
```

## 14. Database Design
Eleven tables managed by Alembic revisions `20261218_0001` through `20261221_0006`:
- `users` (UUID PK, Argon2 check constraint, role enum, `token_version`)
- `refresh_tokens` (family-based rotation & reuse detection)
- `locations` (WGS84 range constraints)
- `disaster_events` (`REPORTED` -> `ACTIVE` -> `RESOLVED`, verification audit)
- `sos_requests` (structured emergency details, urgency, status, links)
- `priority_assessments` (score 0–100, category enum, AI fallback flags, override reason check)
- `rescue_teams` (specialization, status, capacity, skills/equipment JSON, live WGS84 GPS)
- `rescue_assignments` (unique `(sos_request_id, rescue_team_id)`, lifecycle timestamps, `cancelled_requires_reason` check)
- `status_history` (immutable audit trail across entities)
- `notifications` (user-scoped read/unread consistency constraint)
- `offline_messages` (unique `client_message_id` idempotency key for software simulation)

## 15. Module Descriptions
1. **Authentication & RBAC Module:** Argon2 hashing, HS256 JWT, HttpOnly cookies, CSRF double-submit, refresh rotation, deny-by-default permissions, IDOR checks.
2. **Disaster Intelligence & ML Module:** GDACS raw data manifest, SHA-256 verification, EDA, leakage audit, model comparison, joblib persistence.
3. **Explainable Priority Engine:** 7 weighted factors, fallback safety when ML inputs fail/missing, officer overrides, FIFO benchmark.
4. **GIS Disaster Map:** Leaflet + OSM + Offline Sector Grid, priority colors, filters, invalid-coordinate counting, zero PII on markers.
5. **Rescue Coordination:** Team CRUD, leader lookup, live GPS/availability updates, advisory Haversine + capability recommendations, assignment lifecycle tracking.
6. **Real-Time Notifications:** Authenticated WebSocket hub (`WS /api/v1/notifications/ws`), short-window deduplication, bell center UI with reconnect backoff.
7. **Offline Communication Simulation:** Persistent `localStorage` queue + backend `offline_messages` idempotency store, retries, status badges (software-only simulation).
8. **Analytics Dashboard:** Real-DB KPIs, 6 SVG charts, filters, sanitized CSV export.

## 16. Algorithms and Methodology
- **Priority Scoring:** Weighted sum across emergency category, AI/reported severity, people affected, medical need, life-threatening flags, wait time, and location/hazard context (`CRITICAL >= 75`, `HIGH 55–74`, `MEDIUM 30–54`, `LOW < 30`) with a transparent `+20` life-safety floor for critical trapped/medical requests.
- **Advisory Team Ranking:** Eligibility gate (active, `AVAILABLE`, not already assigned) + Availability (30) + Specialization/Skills (25) + Equipment (15) + Haversine Distance (20) + Staffing/Workload (10).

## 17. Dataset Description
- **Source:** GDACS Global Disaster Alert and Coordination System Multi-Hazard Catalog (UN OCHA & European Commission).
- **Raw Snapshot:** `backend/data/raw/gdacs_disasters_raw.json` (SHA-256: `c7c9f362a0597156d379f7f98acbbdca6af5ca75ca720bbf115e7b69914b02c2`).
- **Cleaned Records:** `1,815` rows (`train: 1,089`, `validation: 363`, `test: 363`, stratified by `alertlevel`: `GREEN`, `ORANGE`, `RED`).
- **Leakage Audit:** Excluded `alertscore`, `episodealertlevel`, `severity_text`, `glide`, `eventname`, date-window columns, `duration_hours`, and global outlier flags.

## 18. Machine Learning Implementation
Trained with `scikit-learn 1.6.1`, `random_state=42`, 5-fold stratified CV on training set, selected on validation macro F1 (`Logistic Regression`):

| Model | Val Accuracy | Val Macro F1 | Val Macro ROC-AUC | 5-Fold CV Macro F1 |
| --- | --- | --- | --- | --- |
| **Logistic Regression (Selected)** | `0.9118` | `0.8107` | `0.9691` | `0.7328 ± 0.0385` |
| Decision Tree | `0.8457` | `0.6917` | `0.9215` | `0.6937 ± 0.0291` |
| Random Forest | `0.9146` | `0.7984` | `0.9804` | `0.7441 ± 0.0411` |

- **Held-Out Test Metrics (Logistic Regression, `n=363`):** Accuracy `0.8678`, Balanced Accuracy `0.7906`, Macro Precision `0.7134`, Macro Recall `0.7906`, Macro F1 `0.7394`, Weighted F1 `0.8811`, Macro ROC-AUC (OvR) `0.9454`.
- **Validation Status:** `OFFLINE_EVALUATED_PENDING_INDEPENDENT_FIELD_TESTING`.

## 19. GIS Implementation
Interactive React Leaflet map (`CommandMap.jsx`) supporting Tactical Dark (CSS-filtered OSM, zero API key required), standard OpenStreetMap, and an Offline Canvas Sector Grid. Markers display emergency category, priority color, status, and timestamp while excluding citizen contact details.

## 20. Rescue Coordination Methodology
Explicit human-in-the-loop workflow: officers review ranked recommendations with full scoring reasons and click **Approve & Assign Team** to create a dispatch. Transitions follow `PENDING -> ASSIGNED -> ACCEPTED -> EN_ROUTE / ON_SITE / IN_PROGRESS -> COMPLETED`, with `CANCELLED` requiring a mandatory reason and `ABORTED` supported for failed field runs.

## 21. Testing Methodology
Unit, integration, RBAC/IDOR, DB constraint, ML leakage, WebSocket auth, offline deduplication, analytics, and frontend component/flow tests using `pytest` (isolated SQLite with foreign keys) and `vitest` (JSDOM).

## 22. Actual Experimental Results
From `backend/data/reports/system_evaluation_report.json`:
- **Priority Engine vs FIFO (8 identical scenarios):**
  - Average Critical Rank: `7.5` (FIFO) vs **`1.5`** (Proposed)
  - Critical in Top 2: `0` (FIFO) vs **`2`** (Proposed)
  - Medical in Top 3: `0` (FIFO) vs **`3`** (Proposed)
  - People Served in Top 3: `4` (FIFO) vs **`9`** (Proposed)
- **Rescue Coordination (in-process):** SOS -> Recommend -> Approve Dispatch latency `126.22 ms`; top match suitability `95/100`; duplicate conflict blocked (`409`).
- **Offline Communication Simulation (software-level):** `5/5` delivered (`100.0%`), `1` duplicate replay prevented, mean sync latency `31.68 ms`.
- **API Latency Baseline (29 in-process requests):** `0.0%` 5xx error rate, mean `31.05 ms`, p50 `14.18 ms`, p95 `65.74 ms`.

## 23. Screenshots
*(Attach live browser captures of Login, Officer Command + Priority Queue, GIS Disaster Map, Rescue Teams, Assignment Recommendations, Offline Queue Simulation, and Analytics Dashboard prior to final academic submission.)*

## 24. Advantages
- End-to-end security (Argon2, JWT, CSRF, RBAC, IDOR, WS auth, rate limiting).
- Transparent, explainable AI-assisted triage with safe fallback and mandatory human approval.
- Zero hardcoded production stats; all analytics computed from actual DB records.
- Reproducible dataset lineage, ML artifacts, Docker Compose, and automated test suites.

## 25. Limitations
- ML evaluation is offline on the global GDACS catalog and requires independent local field validation before operational deployment.
- Offline communication is strictly a software-level store-and-forward simulation; no physical LoRa/ESP32 radio hardware is integrated.
- System latency and migration tests ran in-process over SQLite because no live PostgreSQL instance was running on port `5432` in the development container.
- Live road-network routing (traffic/travel time) is not integrated; team distance uses great-circle Haversine kilometers.

## 26. Conclusion
The system successfully integrates secure authentication, normalized disaster operations data, real-dataset ML severity prediction, explainable prioritization, GIS visualization, advisory rescue coordination, real-time WebSocket notifications, offline queue simulation, and real-DB analytics into a cohesive, tested, and documented final-year engineering project.

## 27. Future Enhancements
1. Live PostgreSQL load testing & container-level CI/CD pipeline.
2. Integration with physical LoRa/ESP32 mesh hardware for true off-grid radio relay.
3. Road-network travel-time routing (OSRM/Valhalla) instead of Haversine distance.
4. Progressive Web App (PWA) mobile client with push notifications and IndexedDB sync.
5. Continuous field feedback loop for periodic ML recalibration and probability calibration.

## 28. References
1. UN OCHA & European Commission, *Global Disaster Alert and Coordination System (GDACS)*, https://www.gdacs.org/
2. Pedregosa et al., *Scikit-learn: Machine Learning in Python*, JMLR 12, 2011.
3. Ramírez, S., *FastAPI Documentation*, https://fastapi.tiangolo.com/
4. OpenStreetMap Contributors & Leaflet, https://leafletjs.com/
5. OWASP Foundation, *Cross-Site Request Forgery Prevention & JWT Cheat Sheets*, https://cheatsheetseries.owasp.org/
