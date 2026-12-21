from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token
from app.models import (
    DisasterType,
    PriorityAssessment,
    PriorityCategory,
    SOSRequest,
    SOSUrgency,
    SeverityLevel,
    StatusHistory,
)
from app.schemas.priority import PriorityPredictRequest
from app.services.priority_benchmark import run_fifo_comparison_benchmark
from app.services.priority_engine import clear_model_cache, evaluate_emergency_priority


def _bearer(auth_app_env, user_key: str) -> dict[str, str]:
    user = auth_app_env["users"][user_key]
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        settings=auth_app_env["settings"],
    )
    return {"Authorization": f"Bearer {token}"}


def test_all_four_priority_categories_and_explainability() -> None:
    # CRITICAL
    crit = evaluate_emergency_priority(
        PriorityPredictRequest(
            emergency_category="Collapsed Structure Rescue",
            description="People trapped indoors and unconscious with active bleeding.",
            reported_urgency=SOSUrgency.CRITICAL,
            people_count=8,
            medical_assistance_needed=True,
            trapped_indoors=True,
            life_threatening_conditions=["bleeding", "unconscious"],
            waiting_time_minutes=20,
            disaster_type=DisasterType.EARTHQUAKE,
            hazard_severity=SeverityLevel.CRITICAL,
            latitude=35.68,
            longitude=139.69,
            iso3="JPN",
            source="NEIC",
            severity_value=7.5,
            eq_depth_km=10.0,
        )
    )
    assert crit.priority_category == PriorityCategory.CRITICAL
    assert crit.priority_score >= 75
    assert crit.requires_officer_verification is True
    assert len(crit.reasons) >= 4
    assert "uncalibrated" in crit.ai_prediction.score_calibration_notice.lower()
    assert crit.ai_prediction.ai_available is True
    assert crit.ai_prediction.used_fallback is False

    # HIGH
    high = evaluate_emergency_priority(
        PriorityPredictRequest(
            emergency_category="Flood Evacuation",
            description="Family requesting boat evacuation from upper floor.",
            reported_urgency=SOSUrgency.HIGH,
            people_count=6,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=30,
            disaster_type=DisasterType.FLOOD,
            hazard_severity=SeverityLevel.HIGH,
            latitude=22.57,
            longitude=88.36,
            iso3="IND",
            source="GLOFAS",
        )
    )
    assert high.priority_category == PriorityCategory.HIGH
    assert 55 <= high.priority_score < 75

    # MEDIUM
    med = evaluate_emergency_priority(
        PriorityPredictRequest(
            emergency_category="Medical Checkup",
            description="Routine blood pressure check requested at shelter.",
            reported_urgency=SOSUrgency.MEDIUM,
            people_count=2,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=45,
        )
    )
    assert med.priority_category == PriorityCategory.MEDIUM
    assert 30 <= med.priority_score < 55
    assert med.ai_prediction.used_fallback is True

    # LOW
    low = evaluate_emergency_priority(
        PriorityPredictRequest(
            emergency_category="Supply Inquiry",
            description="Asking when drinking water bottles will arrive.",
            reported_urgency=SOSUrgency.LOW,
            people_count=1,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=5,
        )
    )
    assert low.priority_category == PriorityCategory.LOW
    assert low.priority_score < 30


def test_missing_inputs_and_model_prediction_failure_trigger_honest_fallback(tmp_path: Path) -> None:
    clear_model_cache()

    # Missing ML features -> fallback without fabricating AI prediction
    missing_res = evaluate_emergency_priority(
        PriorityPredictRequest(
            emergency_category="Medical Assistance",
            people_count=2,
            medical_assistance_needed=True,
        )
    )
    assert missing_res.ai_prediction.ai_available is False
    assert missing_res.ai_prediction.predicted_severity_level is None
    assert missing_res.ai_prediction.uncalibrated_class_scores is None
    assert missing_res.ai_prediction.used_fallback is True
    assert "Missing required ML input" in (missing_res.ai_prediction.fallback_reason or "")

    # Missing/corrupted model directory -> graceful fallback, never crashes or fabricates
    missing_dir = tmp_path / "no_models_here"
    missing_dir.mkdir()
    fail_res = evaluate_emergency_priority(
        PriorityPredictRequest(
            emergency_category="Earthquake Rescue",
            reported_urgency=SOSUrgency.HIGH,
            people_count=4,
            disaster_type=DisasterType.EARTHQUAKE,
            latitude=35.6,
            longitude=139.6,
            severity_value=6.8,
            eq_depth_km=12.0,
        ),
        models_dir=missing_dir,
    )
    assert fail_res.ai_prediction.ai_available is False
    assert fail_res.ai_prediction.predicted_severity_level is None
    assert fail_res.ai_prediction.used_fallback is True
    assert "ML inference unavailable" in (fail_res.ai_prediction.fallback_reason or "")


def test_fifo_comparison_benchmark_outperforms_arrival_order_on_critical_cases() -> None:
    bench = run_fifo_comparison_benchmark()
    assert bench.scenario_count == 8
    assert bench.proposed_metrics.critical_in_top_2 == 2
    assert bench.fifo_metrics.critical_in_top_2 == 0
    assert bench.proposed_metrics.avg_critical_rank < bench.fifo_metrics.avg_critical_rank
    # Proposed list strictly ordered Critical -> High -> Medium -> Low
    tier_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    ranks = [tier_order[item.priority_category] for item in bench.scenarios]
    assert ranks == sorted(ranks)


def test_priority_apis_auth_invalid_inputs_sorting_override_and_persistence(auth_app_env) -> None:
    app = auth_app_env["app"]
    SessionFactory = auth_app_env["session_factory"]

    citizen_a_hdr = _bearer(auth_app_env, "citizen_a")
    citizen_b_hdr = _bearer(auth_app_env, "citizen_b")
    officer_hdr = _bearer(auth_app_env, "officer")
    rescue_a_hdr = _bearer(auth_app_env, "rescue_a")

    with TestClient(app) as client:
        # Unauthenticated rejected
        assert client.post("/api/priority/predict", json={}).status_code == 401
        assert client.get("/api/priority/requests").status_code == 401
        assert client.get("/api/priority/benchmark").status_code == 401

        # Invalid input validation (422)
        assert (
            client.post(
                "/api/priority/predict",
                headers=citizen_a_hdr,
                json={"emergency_category": "Fire", "people_count": 0},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/priority/predict",
                headers=citizen_a_hdr,
                json={"emergency_category": "Flood", "latitude": 120.0, "longitude": 70.0},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/priority/predict",
                headers=citizen_a_hdr,
                json={"emergency_category": "Flood", "waiting_time_minutes": -10},
            ).status_code
            == 422
        )

        # Valid stateless preview works cleanly
        preview = client.post(
            "/api/priority/predict",
            headers=citizen_a_hdr,
            json={
                "emergency_category": "Collapsed Structure",
                "people_count": 4,
                "medical_assistance_needed": True,
                "trapped_indoors": True,
                "disaster_type": "EARTHQUAKE",
                "latitude": 35.6,
                "longitude": 139.6,
                "severity_value": 7.2,
                "eq_depth_km": 10.0,
            },
        )
        assert preview.status_code == 200
        assert preview.json()["priority_category"] == "CRITICAL"

        # Seed two SOS requests (LOW created first, CRITICAL created second)
        loc_resp = client.post(
            "/api/v1/locations",
            headers=citizen_a_hdr,
            json={
                "name": "Riverside Hub",
                "city": "Portland",
                "state_province": "Oregon",
                "country_code": "US",
                "latitude": 45.515,
                "longitude": -122.678,
            },
        )
        assert loc_resp.status_code == 201
        loc_id = loc_resp.json()["id"]

        low_sos = client.post(
            "/api/v1/sos",
            headers=citizen_a_hdr,
            json={
                "location_id": loc_id,
                "emergency_type": "Supply Inquiry",
                "description": "Checking bottled water drop-off schedule.",
                "people_count": 1,
                "urgency": "LOW",
            },
        )
        assert low_sos.status_code == 201
        low_id = low_sos.json()["id"]

        crit_sos = client.post(
            "/api/v1/sos",
            headers=citizen_a_hdr,
            json={
                "location_id": loc_id,
                "emergency_type": "Trapped Structure Fire",
                "description": "Four people trapped indoors with smoke and bleeding.",
                "people_count": 4,
                "urgency": "CRITICAL",
                "trapped_indoors": True,
                "medical_assistance_needed": True,
            },
        )
        assert crit_sos.status_code == 201
        crit_id = crit_sos.json()["id"]

        # Authorization checks
        assert client.get("/api/priority/requests", headers=citizen_a_hdr).status_code == 403
        assert client.get("/api/priority/requests", headers=rescue_a_hdr).status_code == 403
        assert client.get("/api/priority/benchmark", headers=citizen_a_hdr).status_code == 403
        assert client.get(f"/api/priority/{low_id}", headers=citizen_b_hdr).status_code == 403
        assert client.get(f"/api/priority/{low_id}", headers=citizen_a_hdr).status_code == 200

        # Officer list sorted Critical first ahead of earlier Low
        queue_resp = client.get("/api/priority/requests", headers=officer_hdr)
        assert queue_resp.status_code == 200
        queue = queue_resp.json()
        assert len(queue) == 2
        assert queue[0]["sos_id"] == crit_id
        assert queue[0]["priority_category"] == "CRITICAL"
        assert queue[1]["sos_id"] == low_id
        assert queue[1]["priority_category"] == "LOW"

        # Category filter works
        crit_only = client.get("/api/priority/requests?category=CRITICAL", headers=officer_hdr).json()
        assert [item["sos_id"] for item in crit_only] == [crit_id]

        # Override authorization & mandatory reason validation
        assert (
            client.patch(
                f"/api/priority/{low_id}/override",
                headers=citizen_a_hdr,
                json={"priority_category": "CRITICAL", "reason": "Attempted self-escalation"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/priority/{low_id}/override",
                headers=officer_hdr,
                json={"priority_category": "HIGH", "reason": "no"},
            ).status_code
            == 422
        )

        override_resp = client.patch(
            f"/api/priority/{low_id}/override",
            headers=officer_hdr,
            json={
                "priority_category": "HIGH",
                "priority_score": 71,
                "reason": "Caller updated report: insulin-dependent resident on site.",
            },
        )
        assert override_resp.status_code == 200
        overridden = override_resp.json()
        assert overridden["priority_category"] == "HIGH"
        assert overridden["priority_score"] == 71
        assert overridden["is_override"] is True
        assert "insulin-dependent" in overridden["override_reason"]
        assert len(overridden["assessment_history"]) == 2

        # Verify persistence directly in DB + StatusHistory audit
        with SessionFactory() as db:
            saved_sos = db.get(SOSRequest, uuid.UUID(low_id))
            assert saved_sos is not None and saved_sos.priority_score == 71
            assessments = db.scalars(
                select(PriorityAssessment).where(PriorityAssessment.sos_request_id == saved_sos.id)
            ).all()
            assert len(assessments) == 2
            assert any(a.is_override and a.overridden_by_id is not None for a in assessments)
            history = db.scalars(
                select(StatusHistory).where(StatusHistory.sos_request_id == saved_sos.id)
            ).all()
            assert any("Officer priority override" in (h.change_reason or "") for h in history)

        # Benchmark endpoint works for Officer
        bench_resp = client.get("/api/priority/benchmark", headers=officer_hdr)
        assert bench_resp.status_code == 200
        assert bench_resp.json()["proposed_metrics"]["critical_in_top_2"] == 2


def test_alembic_0004_migration_and_override_reason_db_constraint(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_phase8.db"
    db_url = f"sqlite:///{db_file}"
    backend_dir = Path(__file__).resolve().parents[1]

    monkeypatch.setenv("ALEMBIC_DATABASE_URL", db_url)
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    inspector = inspect(engine)
    assert "priority_assessments" in inspector.get_table_names()

    SessionLocal = sessionmaker(bind=engine, class_=Session)
    with SessionLocal() as db:
        bad = PriorityAssessment(
            sos_request_id=uuid.uuid4(),
            priority_score=80,
            priority_category=PriorityCategory.CRITICAL,
            reasons_json="[]",
            factor_breakdown_json="{}",
            recommended_action="Immediate review",
            is_override=True,
            override_reason=None,
        )
        db.add(bad)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    engine.dispose()

    command.downgrade(cfg, "20261218_0003")
    after_engine = create_engine(db_url)
    assert "priority_assessments" not in inspect(after_engine).get_table_names()
    after_engine.dispose()
