# Final Year Project Presentation — PPT Slide Outline

1. **Title Slide:** AI-Based Disaster Intelligence and Rescue Coordination System | Team, Guide, Department, Date
2. **Problem Statement:** Delayed triage under FIFO dispatch, scattered citizen SOS reports, poor resource matching, lack of real-time visibility and auditability
3. **Objectives:** Secure RBAC platform, real-dataset ML hazard triage, explainable emergency prioritization, GIS map, advisory team recommendations, real-time notifications, offline simulation, real-DB analytics
4. **Existing vs Proposed System:** Comparison table (FIFO vs AI-assisted explainable prioritization, manual calls vs GIS + advisory matching, unencrypted vs Argon2 + JWT + CSRF + RBAC)
5. **System Architecture:** React + Vite + Tailwind + Leaflet <-> FastAPI + WebSocket + SQLAlchemy + Scikit-learn <-> PostgreSQL (`mermaid` diagram from Final Report)
6. **Security & Authentication:** Argon2, HS256 JWT with `token_version`, HttpOnly cookies + CSRF double-submit, refresh rotation, RBAC + IDOR checks, WS auth, rate limiting
7. **Database Design (ER Diagram):** 10 normalized tables (`users`, `refresh_tokens`, `locations`, `disaster_events`, `sos_requests`, `priority_assessments`, `rescue_teams`, `rescue_assignments`, `status_history`, `notifications`, `offline_messages`)
8. **Disaster Intelligence & ML Pipeline:** GDACS multi-hazard catalog (1,815 cleaned rows), leakage audit, Logistic Regression vs Decision Tree vs Random Forest (held-out test accuracy `0.8678`, macro F1 `0.7394`, macro ROC-AUC `0.9454`)
9. **Explainable Emergency Prioritization Engine:** 7 weighted factors, rule-based fallback, officer override with mandatory reason, FIFO comparison (`avg_critical_rank`: `7.5 -> 1.5`, `critical_in_top_2`: `0 -> 2`)
10. **Interactive GIS Map & Rescue Coordination:** Priority-colored Leaflet markers (no PII), offline sector grid, Haversine distance + skills/equipment/capacity ranking, explicit officer approval workflow
11. **Real-Time Notifications & Offline Simulation:** Authenticated WebSocket hub + short-window deduplication + software-level persistent local queue with idempotency keys (no LoRa/ESP32 hardware claimed)
12. **Analytics Dashboard & Export:** 10 real-DB KPIs, 6 charts, date/category/priority/status filters, sanitized CSV export
13. **Testing, Performance & Docker:** Backend pytest suite, 13 frontend Vitest tests, Vite production build, API latency baseline (p50 `14.18 ms`, p95 `65.74 ms` in-process), Docker Compose
14. **Limitations & Honest Scope:** Offline-evaluated ML pending field validation, software-only offline simulation, single-process SQLite benchmark vs production PostgreSQL
15. **Conclusion & Future Enhancements:** Summary of verified achievements; future roadmap (live PostgreSQL load testing, physical LoRa/ESP32 mesh hardware, mobile PWA, multi-agency federation)
