"""Reproducible system, coordination, offline-sim, priority-vs-FIFO, and API latency evaluation."""

from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import tempfile
import time

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.core.security_headers import auth_rate_limiter
from app.database.connection import Base, get_db
from app.main import create_app
from app.models import User, UserRole
from app.services.priority_benchmark import run_fifo_comparison_benchmark
from tests.conftest import build_test_settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ML_METRICS_PATH = BACKEND_ROOT / "data" / "reports" / "ml" / "ml_evaluation_metrics.json"
OUT_JSON = BACKEND_ROOT / "data" / "reports" / "system_evaluation_report.json"
OUT_MD = BACKEND_ROOT / "data" / "reports" / "system_evaluation_report.md"


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


def run_system_evaluation() -> dict:
    ml_metrics = {}
    if ML_METRICS_PATH.exists():
        ml_metrics = json.loads(ML_METRICS_PATH.read_text(encoding="utf-8"))

    priority_bench = run_fifo_comparison_benchmark().model_dump()

    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "eval_runtime.db"
        engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
        settings = build_test_settings(rate_limit_auth_per_minute=1000)
        auth_rate_limiter.reset()

        with SessionLocal() as db:
            officer = User(
                full_name="Eval Officer",
                email="eval.officer@agency.gov",
                hashed_password=hash_password("EvalOfficer123!"),
                role=UserRole.OFFICER,
                is_active=True,
                is_verified=True,
            )
            rescue = User(
                full_name="Eval Rescue",
                email="eval.rescue@agency.gov",
                hashed_password=hash_password("EvalRescue123!"),
                role=UserRole.RESCUE_MEMBER,
                is_active=True,
                is_verified=True,
            )
            citizen = User(
                full_name="Eval Citizen",
                email="eval.citizen@example.com",
                hashed_password=hash_password("EvalCitizen123!"),
                role=UserRole.CITIZEN,
                is_active=True,
                is_verified=True,
            )
            db.add_all([officer, rescue, citizen])
            db.commit()
            for u in (officer, rescue, citizen):
                db.refresh(u)

        def override_db():
            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app = create_app()
        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_settings] = lambda: settings

        officer_hdr = {
            "Authorization": f"Bearer {create_access_token(user_id=officer.id, role=officer.role, token_version=1, settings=settings)}"
        }
        rescue_hdr = {
            "Authorization": f"Bearer {create_access_token(user_id=rescue.id, role=rescue.role, token_version=1, settings=settings)}"
        }
        citizen_hdr = {
            "Authorization": f"Bearer {create_access_token(user_id=citizen.id, role=citizen.role, token_version=1, settings=settings)}"
        }

        api_timings_ms: list[float] = []
        error_count = 0
        total_requests = 0

        def timed(fn, *args, **kwargs):
            nonlocal error_count, total_requests
            t0 = time.perf_counter()
            resp = fn(*args, **kwargs)
            api_timings_ms.append((time.perf_counter() - t0) * 1000.0)
            total_requests += 1
            if resp.status_code >= 500:
                error_count += 1
            return resp

        with TestClient(app) as client:
            # Create team + SOS + full recommendation + assignment workflow
            t_team = timed(
                client.post,
                "/api/v1/rescue-teams",
                headers=officer_hdr,
                json={
                    "team_code": "TEAM-EVAL-01",
                    "name": "Eval Swift Water",
                    "specialization": "WATER_RESCUE",
                    "leader_id": str(rescue.id),
                    "capacity": 6,
                    "active_members_count": 5,
                    "skills": ["water", "medical"],
                    "equipment": ["zodiac boat", "oxygen"],
                    "current_latitude": 19.08,
                    "current_longitude": 72.88,
                },
            )
            team_id = t_team.json()["id"]

            t_sos_start = time.perf_counter()
            sos_resp = timed(
                client.post,
                "/api/v1/sos",
                headers=citizen_hdr,
                json={
                    "emergency_type": "Flood Rescue",
                    "description": "Family trapped on roof needing oxygen.",
                    "people_count": 4,
                    "reported_urgency": "CRITICAL",
                    "medical_assistance_needed": True,
                    "trapped_indoors": True,
                    "location": {
                        "name": "Eval Bridge",
                        "city": "Metroville",
                        "state_province": "CA",
                        "country_code": "US",
                        "latitude": 19.076,
                        "longitude": 72.877,
                    },
                },
            )
            sos_id = sos_resp.json()["id"]

            rec_resp = timed(
                client.get,
                f"/api/v1/assignments/recommendations/{sos_id}",
                headers=officer_hdr,
            )
            top_rec = rec_resp.json()["recommendations"][0]

            assign_resp = timed(
                client.post,
                "/api/v1/assignments",
                headers=officer_hdr,
                json={"sos_request_id": sos_id, "rescue_team_id": team_id},
            )
            assign_id = assign_resp.json()["id"]
            assignment_latency_ms = round((time.perf_counter() - t_sos_start) * 1000.0, 2)

            # Conflict prevention check (duplicate -> 409)
            dup_resp = client.post(
                "/api/v1/assignments",
                headers=officer_hdr,
                json={"sos_request_id": sos_id, "rescue_team_id": team_id},
            )
            conflict_blocked = dup_resp.status_code == 409

            timed(client.post, f"/api/v1/assignments/{assign_id}/accept", headers=rescue_hdr)
            timed(
                client.patch,
                f"/api/v1/assignments/{assign_id}/progress",
                headers=rescue_hdr,
                json={"status": "IN_PROGRESS", "people_rescued": 2, "notes": "Active rescue"},
            )
            timed(
                client.post,
                f"/api/v1/assignments/{assign_id}/complete",
                headers=rescue_hdr,
                json={"status": "COMPLETED", "people_rescued": 4, "completion_notes": "All rescued"},
            )

            # Offline communication simulation test (5 messages + 1 duplicate replay)
            offline_latencies_ms: list[float] = []
            delivered = 0
            duplicates_caught = 0
            for idx in range(5):
                t0 = time.perf_counter()
                r = timed(
                    client.post,
                    "/api/v1/offline-sim/sync",
                    headers=citizen_hdr,
                    json={
                        "client_message_id": f"OFF-EVAL-MSG-00{idx}",
                        "message_type": "SOS_STATUS",
                        "subject": f"Eval Offline Check {idx}",
                        "body": "Simulated delayed packet after outage recovery.",
                        "retry_count": 2 if idx % 2 == 0 else 1,
                    },
                )
                offline_latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                if r.status_code == 201 and r.json().get("status") == "DELIVERED":
                    delivered += 1

            replay = timed(
                client.post,
                "/api/v1/offline-sim/sync",
                headers=citizen_hdr,
                json={
                    "client_message_id": "OFF-EVAL-MSG-000",
                    "message_type": "SOS_STATUS",
                    "subject": "Eval Offline Check 0",
                    "body": "Duplicate retry packet.",
                    "retry_count": 3,
                },
            )
            if replay.status_code == 201 and replay.json().get("duplicate") is True:
                duplicates_caught += 1

            # Sample read endpoints for latency baseline
            for _ in range(5):
                timed(client.get, "/api/v1/map/data", headers=officer_hdr)
                timed(client.get, "/api/v1/analytics/summary", headers=officer_hdr)
                timed(client.get, "/api/v1/priority/requests", headers=officer_hdr)

            analytics = timed(client.get, "/api/v1/analytics/summary", headers=officer_hdr).json()

        app.dependency_overrides.clear()
        engine.dispose()

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment_note": "In-process FastAPI TestClient over isolated SQLite database (not a production PostgreSQL load test).",
        "ml_evaluation_reference": {
            "selected_model": ml_metrics.get("selected_model_name"),
            "held_out_test_metrics": ml_metrics.get("held_out_test_metrics"),
            "validation_status": ml_metrics.get("validation_status"),
        },
        "priority_vs_fifo": priority_bench,
        "rescue_coordination": {
            "end_to_end_assignment_workflow_ms": assignment_latency_ms,
            "top_recommendation_code": top_rec.get("team_code"),
            "top_recommendation_suitability_score": top_rec.get("suitability_score"),
            "duplicate_assignment_conflict_blocked": conflict_blocked,
            "post_completion_team_utilization_percent": analytics["kpis"]["team_utilization_percent"],
        },
        "offline_communication_simulation": {
            "messages_sent": 5,
            "messages_delivered": delivered,
            "delivery_success_rate_percent": round((delivered / 5) * 100.0, 1),
            "duplicate_replays_prevented": duplicates_caught,
            "mean_sync_latency_ms": round(statistics.mean(offline_latencies_ms), 2),
            "hardware_note": "Software-level simulation only; no LoRa/ESP32 hardware measured.",
        },
        "api_performance": {
            "total_requests_sampled": total_requests,
            "server_5xx_error_count": error_count,
            "error_rate_percent": round((error_count / max(1, total_requests)) * 100.0, 2),
            "mean_latency_ms": round(statistics.mean(api_timings_ms), 2),
            "p50_latency_ms": _percentile(api_timings_ms, 50),
            "p95_latency_ms": _percentile(api_timings_ms, 95),
        },
        "limitations": [
            "Measured using FastAPI TestClient and SQLite in a single process; production PostgreSQL concurrency and network RTT are not measured here.",
            "ML metrics reflect offline evaluation on the GDACS multi-hazard catalog (1,815 cleaned rows) and require independent field validation.",
            "Offline communication metrics measure software store-and-forward queue sync, not physical LoRa/ESP32 radio propagation.",
        ],
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

    test_m = (report["ml_evaluation_reference"]["held_out_test_metrics"] or {})
    md_lines = [
        "# System & Performance Evaluation Report",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}`",
        f"- **Measurement Environment:** {report['environment_note']}",
        "",
        "## 1. Machine Learning Model (Held-Out Test Set — GDACS Catalog)",
        f"- **Selected Model:** `{report['ml_evaluation_reference']['selected_model']}`",
        f"- **Validation Status:** `{report['ml_evaluation_reference']['validation_status']}`",
        f"- **Accuracy:** `{test_m.get('accuracy')}`",
        f"- **Macro Precision:** `{test_m.get('macro_precision')}`",
        f"- **Macro Recall:** `{test_m.get('macro_recall')}`",
        f"- **Macro F1:** `{test_m.get('macro_f1')}`",
        f"- **Macro ROC-AUC (OvR):** `{test_m.get('macro_roc_auc_ovr')}`",
        "",
        "## 2. Rescue Coordination (Measured In-Process)",
        f"- **SOS -> Recommend -> Officer Approve Dispatch Latency:** `{assignment_latency_ms} ms`",
        f"- **Top Recommended Team:** `{top_rec.get('team_code')}` (score `{top_rec.get('suitability_score')}/100`)",
        f"- **Duplicate Assignment Conflict Blocked (`409`):** `{conflict_blocked}`",
        "",
        "## 3. Offline Communication Simulation (Software-Level)",
        f"- **Delivery Success Rate:** `{report['offline_communication_simulation']['delivery_success_rate_percent']}%` ({delivered}/5)",
        f"- **Duplicate Replays Prevented:** `{duplicates_caught}`",
        f"- **Mean Sync Latency:** `{report['offline_communication_simulation']['mean_sync_latency_ms']} ms`",
        "",
        "## 4. API Latency Baseline (In-Process TestClient)",
        f"- **Total Requests Sampled:** `{total_requests}`",
        f"- **5xx Error Rate:** `{report['api_performance']['error_rate_percent']}%`",
        f"- **Mean / p50 / p95 Latency:** `{report['api_performance']['mean_latency_ms']} / {report['api_performance']['p50_latency_ms']} / {report['api_performance']['p95_latency_ms']} ms`",
        "",
        "## 5. Limitations",
        *[f"- {lim}" for lim in report["limitations"]],
    ]
    OUT_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    result = run_system_evaluation()
    print(json.dumps(result["api_performance"], indent=2))
    print(json.dumps(result["offline_communication_simulation"], indent=2))
