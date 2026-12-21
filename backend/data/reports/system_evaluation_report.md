# System & Performance Evaluation Report

- **Generated (UTC):** `2026-12-21T16:44:37.448524+00:00`
- **Measurement Environment:** In-process FastAPI TestClient over isolated SQLite database (not a production PostgreSQL load test).

## 1. Machine Learning Model (Held-Out Test Set — GDACS Catalog)
- **Selected Model:** `Logistic Regression`
- **Validation Status:** `OFFLINE_EVALUATED_PENDING_INDEPENDENT_FIELD_TESTING`
- **Accuracy:** `0.8678`
- **Macro Precision:** `0.7134`
- **Macro Recall:** `0.7906`
- **Macro F1:** `0.7394`
- **Macro ROC-AUC (OvR):** `0.9454`

## 2. Rescue Coordination (Measured In-Process)
- **SOS -> Recommend -> Officer Approve Dispatch Latency:** `126.22 ms`
- **Top Recommended Team:** `TEAM-EVAL-01` (score `95/100`)
- **Duplicate Assignment Conflict Blocked (`409`):** `True`

## 3. Offline Communication Simulation (Software-Level)
- **Delivery Success Rate:** `100.0%` (5/5)
- **Duplicate Replays Prevented:** `1`
- **Mean Sync Latency:** `31.68 ms`

## 4. API Latency Baseline (In-Process TestClient)
- **Total Requests Sampled:** `29`
- **5xx Error Rate:** `0.0%`
- **Mean / p50 / p95 Latency:** `31.05 / 14.18 / 65.74 ms`

## 5. Limitations
- Measured using FastAPI TestClient and SQLite in a single process; production PostgreSQL concurrency and network RTT are not measured here.
- ML metrics reflect offline evaluation on the GDACS multi-hazard catalog (1,815 cleaned rows) and require independent field validation.
- Offline communication metrics measure software store-and-forward queue sync, not physical LoRa/ESP32 radio propagation.
