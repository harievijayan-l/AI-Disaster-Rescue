"""Database-integrated prioritization service with persistence, sorting, and officer override audit."""

from datetime import timezone
import json
from pathlib import Path
import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import verify_mission_assignment, verify_resource_ownership
from app.intelligence.ml.train_evaluate import DEFAULT_MODELS_DIR
from app.models import (
    NotificationType,
    PriorityAssessment,
    PriorityCategory,
    RescueAssignment,
    SOSRequest,
    SOSStatus,
    TrackedEntityType,
    User,
    UserRole,
    utc_now,
)
from app.schemas.priority import (
    AIPredictionBlock,
    PrioritizedSOSDetailResponse,
    PrioritizedSOSItemResponse,
    PriorityAssessmentRecordRead,
    PriorityFactorBreakdown,
    PriorityOverrideRequest,
    PriorityPredictRequest,
    PriorityPredictResponse,
)
from app.services.operations_helpers import create_notification, record_status_history
from app.services.priority_engine import (
    RECOMMENDED_ACTIONS,
    SCORE_CALIBRATION_NOTICE,
    default_score_for_category,
    evaluate_emergency_priority,
    sort_prioritized_key,
)


def _waiting_minutes(sos: SOSRequest) -> float:
    created = sos.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return max(0.0, round((utc_now() - created).total_seconds() / 60.0, 2))


def _build_predict_request_from_sos(sos: SOSRequest) -> PriorityPredictRequest:
    loc = sos.location
    event = sos.disaster_event
    return PriorityPredictRequest(
        emergency_category=sos.emergency_type,
        description=sos.description,
        reported_urgency=sos.urgency,
        people_count=sos.people_count,
        medical_assistance_needed=sos.medical_assistance_needed,
        trapped_indoors=sos.trapped_indoors,
        waiting_time_minutes=_waiting_minutes(sos),
        disaster_type=event.disaster_type if event is not None else None,
        hazard_severity=event.severity if event is not None else None,
        location_name=loc.name if loc is not None else None,
        latitude=float(loc.latitude) if loc is not None and loc.latitude is not None else None,
        longitude=float(loc.longitude) if loc is not None and loc.longitude is not None else None,
    )


def _record_to_schema(record: PriorityAssessment) -> PriorityAssessmentRecordRead:
    return PriorityAssessmentRecordRead(
        id=record.id,
        sos_request_id=record.sos_request_id,
        priority_score=record.priority_score,
        priority_category=record.priority_category,
        ai_predicted_level=record.ai_predicted_level,
        ai_model_name=record.ai_model_name,
        ai_model_scores=(
            json.loads(record.ai_model_scores_json) if record.ai_model_scores_json else None
        ),
        ai_used_fallback=record.ai_used_fallback,
        fallback_reason=record.fallback_reason,
        reasons=json.loads(record.reasons_json) if record.reasons_json else [],
        factor_breakdown=(
            json.loads(record.factor_breakdown_json) if record.factor_breakdown_json else {}
        ),
        recommended_action=record.recommended_action,
        is_override=record.is_override,
        overridden_by_id=record.overridden_by_id,
        override_reason=record.override_reason,
        created_at=record.created_at,
    )


def _persist_assessment(
    db: Session,
    sos: SOSRequest,
    evaluation: PriorityPredictResponse,
) -> PriorityAssessment:
    record = PriorityAssessment(
        sos_request_id=sos.id,
        priority_score=evaluation.priority_score,
        priority_category=evaluation.priority_category,
        ai_predicted_level=evaluation.ai_prediction.predicted_severity_level,
        ai_model_name=evaluation.ai_prediction.model_name,
        ai_model_scores_json=(
            json.dumps(evaluation.ai_prediction.uncalibrated_class_scores)
            if evaluation.ai_prediction.uncalibrated_class_scores is not None
            else None
        ),
        ai_used_fallback=evaluation.ai_prediction.used_fallback,
        fallback_reason=evaluation.ai_prediction.fallback_reason,
        reasons_json=json.dumps(evaluation.reasons),
        factor_breakdown_json=json.dumps(evaluation.factor_breakdown.model_dump()),
        recommended_action=evaluation.recommended_action,
        is_override=False,
    )
    sos.priority_score = evaluation.priority_score
    db.add(record)
    return record


def evaluate_and_persist_sos_priority(
    db: Session,
    sos: SOSRequest,
    *,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> PriorityAssessment:
    """Evaluate and persist an explainable priority assessment for a newly created/updated SOS."""
    req = _build_predict_request_from_sos(sos)
    evaluation = evaluate_emergency_priority(req, models_dir=models_dir)
    return _persist_assessment(db, sos, evaluation)


def _build_item_response(
    sos: SOSRequest,
    latest_record: PriorityAssessment | None,
    computed: PriorityPredictResponse,
) -> PrioritizedSOSItemResponse:
    wait_min = _waiting_minutes(sos)
    loc = sos.location
    event = sos.disaster_event

    if latest_record is not None and latest_record.is_override:
        ai_scores = (
            json.loads(latest_record.ai_model_scores_json)
            if latest_record.ai_model_scores_json
            else None
        )
        ai_block = AIPredictionBlock(
            ai_available=(latest_record.ai_predicted_level is not None and not latest_record.ai_used_fallback),
            model_name=latest_record.ai_model_name,
            predicted_severity_level=latest_record.ai_predicted_level,
            uncalibrated_class_scores=ai_scores,
            score_calibration_notice=SCORE_CALIBRATION_NOTICE,
            used_fallback=latest_record.ai_used_fallback,
            fallback_reason=latest_record.fallback_reason,
        )
        breakdown_dict = json.loads(latest_record.factor_breakdown_json)
        reasons_list = json.loads(latest_record.reasons_json)
        return PrioritizedSOSItemResponse(
            sos_id=sos.id,
            request_code=sos.request_code,
            emergency_type=sos.emergency_type,
            description=sos.description,
            status=sos.status,
            reported_urgency=sos.urgency,
            people_count=sos.people_count,
            medical_assistance_needed=sos.medical_assistance_needed,
            trapped_indoors=sos.trapped_indoors,
            location_name=loc.name if loc else None,
            city=loc.city if loc else None,
            disaster_type=event.disaster_type.value if event else None,
            waiting_time_minutes=wait_min,
            created_at=sos.created_at,
            priority_score=latest_record.priority_score,
            priority_category=latest_record.priority_category,
            reasons=reasons_list,
            factor_breakdown=PriorityFactorBreakdown(**breakdown_dict),
            ai_prediction=ai_block,
            recommended_action=latest_record.recommended_action,
            is_override=True,
            override_reason=latest_record.override_reason,
            overridden_by_id=latest_record.overridden_by_id,
            requires_officer_verification=True,
        )

    return PrioritizedSOSItemResponse(
        sos_id=sos.id,
        request_code=sos.request_code,
        emergency_type=sos.emergency_type,
        description=sos.description,
        status=sos.status,
        reported_urgency=sos.urgency,
        people_count=sos.people_count,
        medical_assistance_needed=sos.medical_assistance_needed,
        trapped_indoors=sos.trapped_indoors,
        location_name=loc.name if loc else None,
        city=loc.city if loc else None,
        disaster_type=event.disaster_type.value if event else None,
        waiting_time_minutes=wait_min,
        created_at=sos.created_at,
        priority_score=computed.priority_score,
        priority_category=computed.priority_category,
        reasons=computed.reasons,
        factor_breakdown=computed.factor_breakdown,
        ai_prediction=computed.ai_prediction,
        recommended_action=computed.recommended_action,
        is_override=False,
        override_reason=None,
        overridden_by_id=None,
        requires_officer_verification=True,
    )


def _load_sos_full(db: Session, sos_id: uuid.UUID) -> SOSRequest | None:
    stmt = (
        select(SOSRequest)
        .where(SOSRequest.id == sos_id)
        .options(
            joinedload(SOSRequest.location),
            joinedload(SOSRequest.disaster_event),
            joinedload(SOSRequest.priority_assessments),
            joinedload(SOSRequest.rescue_assignments).joinedload(RescueAssignment.rescue_team),
        )
    )
    return db.scalars(stmt).unique().one_or_none()


def list_prioritized_sos_requests(
    db: Session,
    *,
    category: PriorityCategory | None = None,
    status_filter: SOSStatus | None = None,
    used_fallback: bool | None = None,
    is_override: bool | None = None,
    search: str | None = None,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> list[PrioritizedSOSItemResponse]:
    """Return SOS requests sorted Critical -> High -> Medium -> Low, score desc, wait desc."""
    stmt = select(SOSRequest).options(
        joinedload(SOSRequest.location),
        joinedload(SOSRequest.disaster_event),
        joinedload(SOSRequest.priority_assessments),
    )
    if status_filter is not None:
        stmt = stmt.where(SOSRequest.status == status_filter)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                SOSRequest.request_code.ilike(pattern),
                SOSRequest.emergency_type.ilike(pattern),
                SOSRequest.description.ilike(pattern),
            )
        )

    sos_rows = db.scalars(stmt).unique().all()
    items: list[PrioritizedSOSItemResponse] = []
    dirty = False

    for sos in sos_rows:
        assessments = sorted(sos.priority_assessments, key=lambda r: r.created_at, reverse=True)
        latest = assessments[0] if assessments else None
        computed = evaluate_emergency_priority(
            _build_predict_request_from_sos(sos),
            models_dir=models_dir,
        )
        if latest is None:
            latest = _persist_assessment(db, sos, computed)
            dirty = True
        elif not latest.is_override and sos.priority_score != computed.priority_score:
            sos.priority_score = computed.priority_score
            dirty = True

        item = _build_item_response(sos, latest, computed)
        if category is not None and item.priority_category != category:
            continue
        if used_fallback is not None and item.ai_prediction.used_fallback != used_fallback:
            continue
        if is_override is not None and item.is_override != is_override:
            continue
        items.append(item)

    if dirty:
        db.commit()

    items.sort(key=sort_prioritized_key)
    return items


def get_sos_priority_detail(
    db: Session,
    *,
    sos_id: uuid.UUID,
    current_user: User,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> PrioritizedSOSDetailResponse:
    """Fetch explainable priority breakdown and override history after IDOR verification."""
    sos = _load_sos_full(db, sos_id)
    if sos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOS request not found",
        )

    if current_user.role == UserRole.RESCUE_MEMBER:
        assigned_leaders = [
            a.rescue_team.leader_id
            for a in sos.rescue_assignments
            if a.rescue_team and a.rescue_team.leader_id is not None
        ]
        verify_mission_assignment(
            current_user,
            assigned_leaders,
            allow_roles=(UserRole.OFFICER, UserRole.ADMIN),
        )
    else:
        verify_resource_ownership(
            current_user,
            sos.requester_id,
            allow_roles=(UserRole.OFFICER, UserRole.ADMIN),
        )

    assessments = sorted(sos.priority_assessments, key=lambda r: r.created_at, reverse=True)
    computed = evaluate_emergency_priority(
        _build_predict_request_from_sos(sos),
        models_dir=models_dir,
    )

    if not assessments:
        created_record = _persist_assessment(db, sos, computed)
        db.commit()
        db.refresh(created_record)
        assessments = [created_record]

    latest = assessments[0]
    base_item = _build_item_response(sos, latest, computed)
    return PrioritizedSOSDetailResponse(
        **base_item.model_dump(),
        assessment_history=[_record_to_schema(r) for r in assessments],
    )


def override_sos_priority(
    db: Session,
    *,
    sos_id: uuid.UUID,
    officer_user: User,
    payload: PriorityOverrideRequest,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> PrioritizedSOSDetailResponse:
    """Persist an auditable Officer/Admin priority override with mandatory reason logging."""
    sos = _load_sos_full(db, sos_id)
    if sos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOS request not found",
        )

    baseline = evaluate_emergency_priority(
        _build_predict_request_from_sos(sos),
        models_dir=models_dir,
    )
    previous_score = sos.priority_score
    new_score = (
        payload.priority_score
        if payload.priority_score is not None
        else default_score_for_category(payload.priority_category)
    )

    override_reasons = [
        f"OFFICER OVERRIDE by {officer_user.full_name} ({officer_user.role.value}): {payload.reason}",
        *baseline.reasons,
    ]
    override_record = PriorityAssessment(
        sos_request_id=sos.id,
        priority_score=new_score,
        priority_category=payload.priority_category,
        ai_predicted_level=baseline.ai_prediction.predicted_severity_level,
        ai_model_name=baseline.ai_prediction.model_name,
        ai_model_scores_json=(
            json.dumps(baseline.ai_prediction.uncalibrated_class_scores)
            if baseline.ai_prediction.uncalibrated_class_scores is not None
            else None
        ),
        ai_used_fallback=baseline.ai_prediction.used_fallback,
        fallback_reason=baseline.ai_prediction.fallback_reason,
        reasons_json=json.dumps(override_reasons),
        factor_breakdown_json=json.dumps(baseline.factor_breakdown.model_dump()),
        recommended_action=RECOMMENDED_ACTIONS[payload.priority_category],
        is_override=True,
        overridden_by_id=officer_user.id,
        override_reason=payload.reason,
    )
    sos.priority_score = new_score
    db.add(override_record)

    record_status_history(
        db,
        entity_type=TrackedEntityType.SOS_REQUEST,
        entity_id=sos.id,
        changed_by_id=officer_user.id,
        previous_status=f"PRIORITY_{previous_score}",
        new_status=f"PRIORITY_{payload.priority_category.value}_{new_score}",
        change_reason=f"Officer priority override: {payload.reason}",
    )

    if sos.requester_id != officer_user.id:
        create_notification(
            db,
            user_id=sos.requester_id,
            notification_type=NotificationType.ASSIGNMENT_UPDATE,
            title=f"Priority Updated: {sos.request_code}",
            message=f"An officer reviewed your SOS request priority ({payload.priority_category.value}).",
            disaster_event_id=sos.disaster_event_id,
            sos_request_id=sos.id,
        )

    db.commit()
    return get_sos_priority_detail(db, sos_id=sos.id, current_user=officer_user, models_dir=models_dir)
