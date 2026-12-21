import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import verify_mission_assignment, verify_resource_ownership
from app.models import (
    DisasterEvent,
    NotificationType,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    SOSStatus,
    SOSUrgency,
    TrackedEntityType,
    User,
    UserRole,
    utc_now,
)
from app.schemas.sos_request import SOSRequestCreate, SOSRequestUpdateStatus
from app.services.operations_helpers import (
    create_notification,
    generate_entity_code,
    notify_active_officers,
    publish_pending_notifications,
    record_status_history,
    resolve_or_create_location,
)
from app.services.priority_service import evaluate_and_persist_sos_priority

TERMINAL_SOS_STATUSES = frozenset({SOSStatus.RESCUED, SOSStatus.CLOSED, SOSStatus.CANCELLED})


def compute_deterministic_triage_score(
    *,
    urgency: SOSUrgency,
    people_count: int,
    trapped_indoors: bool,
    medical_assistance_needed: bool,
) -> int:
    """Compute a transparent rule-based baseline triage score (0-100) pending ML phase."""
    urgency_base = {
        SOSUrgency.LOW: 20,
        SOSUrgency.MEDIUM: 45,
        SOSUrgency.HIGH: 70,
        SOSUrgency.CRITICAL: 85,
    }[urgency]
    score = urgency_base
    if trapped_indoors:
        score += 6
    if medical_assistance_needed:
        score += 7
    if people_count >= 5:
        score += 5
    elif people_count >= 2:
        score += 2
    return max(0, min(100, score))


def _load_sos_with_details(db: Session, sos_id: uuid.UUID) -> SOSRequest | None:
    stmt = (
        select(SOSRequest)
        .where(SOSRequest.id == sos_id)
        .options(
            joinedload(SOSRequest.location),
            joinedload(SOSRequest.status_history),
            joinedload(SOSRequest.rescue_assignments).joinedload(RescueAssignment.rescue_team),
        )
    )
    return db.scalars(stmt).unique().one_or_none()


def create_sos_request(
    db: Session,
    *,
    current_user: User,
    payload: SOSRequestCreate,
) -> SOSRequest:
    """Submit a new citizen/field SOS distress request bound strictly to current_user.id."""
    if payload.disaster_event_id is not None:
        event = db.get(DisasterEvent, payload.disaster_event_id)
        if event is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced disaster event was not found",
            )
        if current_user.role == UserRole.CITIZEN and not event.is_verified and event.reported_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot link SOS to an unverified event owned by another user",
            )

    location = resolve_or_create_location(
        db,
        location_id=payload.location_id,
        location_data=payload.location,
    )

    priority_score = compute_deterministic_triage_score(
        urgency=payload.urgency,
        people_count=payload.people_count,
        trapped_indoors=payload.trapped_indoors,
        medical_assistance_needed=payload.medical_assistance_needed,
    )

    sos = SOSRequest(
        request_code=generate_entity_code("SOS"),
        requester_id=current_user.id,
        disaster_event_id=payload.disaster_event_id,
        location_id=location.id,
        emergency_type=payload.emergency_type,
        description=payload.description,
        people_count=payload.people_count,
        urgency=payload.urgency,
        status=SOSStatus.PENDING,
        priority_score=priority_score,
        contact_phone=payload.contact_phone or current_user.phone_number,
        trapped_indoors=payload.trapped_indoors,
        medical_assistance_needed=payload.medical_assistance_needed,
    )
    db.add(sos)
    db.flush()

    # Persist initial Phase 8 explainable AI-assisted priority assessment (with fallback safety).
    sos.location = location
    sos.disaster_event = db.get(DisasterEvent, payload.disaster_event_id) if payload.disaster_event_id else None
    evaluate_and_persist_sos_priority(db, sos)

    record_status_history(
        db,
        entity_type=TrackedEntityType.SOS_REQUEST,
        entity_id=sos.id,
        changed_by_id=current_user.id,
        previous_status=None,
        new_status=SOSStatus.PENDING.value,
        change_reason="SOS distress request created",
    )
    notify_active_officers(
        db,
        notification_type=NotificationType.SOS_ALERT,
        title=f"{sos.urgency.value} SOS Alert: {sos.request_code}",
        message=f"{sos.people_count} person(s) require {sos.emergency_type} at {location.name}.",
        exclude_user_id=current_user.id,
        disaster_event_id=sos.disaster_event_id,
        sos_request_id=sos.id,
    )
    db.commit()
    publish_pending_notifications(db)
    return get_sos_request(db, sos_id=sos.id, current_user=current_user)


def list_sos_requests(
    db: Session,
    *,
    current_user: User,
    status_filter: SOSStatus | None = None,
    urgency_filter: SOSUrgency | None = None,
    disaster_event_id: uuid.UUID | None = None,
    search: str | None = None,
) -> list[SOSRequest]:
    """List SOS requests enforced by strict ownership and role-based scoping."""
    stmt = select(SOSRequest).options(joinedload(SOSRequest.location))

    if current_user.role == UserRole.CITIZEN:
        stmt = stmt.where(SOSRequest.requester_id == current_user.id)
    elif current_user.role == UserRole.RESCUE_MEMBER:
        assigned_sos_subquery = (
            select(RescueAssignment.sos_request_id)
            .join(RescueAssignment.rescue_team)
            .where(RescueTeam.leader_id == current_user.id)
        )
        stmt = stmt.where(SOSRequest.id.in_(assigned_sos_subquery))

    if status_filter is not None:
        stmt = stmt.where(SOSRequest.status == status_filter)
    if urgency_filter is not None:
        stmt = stmt.where(SOSRequest.urgency == urgency_filter)
    if disaster_event_id is not None:
        stmt = stmt.where(SOSRequest.disaster_event_id == disaster_event_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                SOSRequest.request_code.ilike(pattern),
                SOSRequest.emergency_type.ilike(pattern),
                SOSRequest.description.ilike(pattern),
            )
        )

    return list(
        db.scalars(
            stmt.order_by(SOSRequest.priority_score.desc(), SOSRequest.created_at.desc())
        ).all()
    )


def get_sos_request(
    db: Session,
    *,
    sos_id: uuid.UUID,
    current_user: User,
) -> SOSRequest:
    """Return an SOS request with audit history after verifying ownership or assignment."""
    sos = _load_sos_with_details(db, sos_id)
    if sos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOS request not found",
        )

    if current_user.role == UserRole.RESCUE_MEMBER:
        assigned_leader_ids = [
            assignment.rescue_team.leader_id
            for assignment in sos.rescue_assignments
            if assignment.rescue_team and assignment.rescue_team.leader_id is not None
        ]
        verify_mission_assignment(
            current_user,
            assigned_leader_ids,
            allow_roles=(UserRole.OFFICER, UserRole.ADMIN),
        )
    else:
        verify_resource_ownership(
            current_user,
            sos.requester_id,
            allow_roles=(UserRole.OFFICER, UserRole.ADMIN),
        )

    sos.status_history.sort(key=lambda item: item.created_at)
    return sos


def update_sos_status(
    db: Session,
    *,
    sos_id: uuid.UUID,
    current_user: User,
    payload: SOSRequestUpdateStatus,
) -> SOSRequest:
    """Update SOS triage/status (Officer/Admin) or allow citizen cancellation of pending own SOS."""
    sos = db.get(SOSRequest, sos_id)
    if sos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOS request not found",
        )

    if current_user.role == UserRole.CITIZEN:
        verify_resource_ownership(current_user, sos.requester_id)
        if payload.status != SOSStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Citizens may only cancel their own SOS request",
            )
        if sos.status not in (SOSStatus.PENDING, SOSStatus.TRIAGED):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot cancel an SOS request after dispatch or rescue completion",
            )
    elif current_user.role not in (UserRole.OFFICER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient role permissions to modify SOS request status",
        )

    if payload.disaster_event_id is not None:
        event = db.get(DisasterEvent, payload.disaster_event_id)
        if event is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced disaster event was not found",
            )
        sos.disaster_event_id = event.id

    previous_status = sos.status.value
    sos.status = payload.status
    if payload.urgency is not None:
        sos.urgency = payload.urgency
    if payload.priority_score is not None:
        sos.priority_score = payload.priority_score

    if payload.status in TERMINAL_SOS_STATUSES:
        sos.resolved_at = sos.resolved_at or utc_now()
    else:
        sos.resolved_at = None

    record_status_history(
        db,
        entity_type=TrackedEntityType.SOS_REQUEST,
        entity_id=sos.id,
        changed_by_id=current_user.id,
        previous_status=previous_status,
        new_status=sos.status.value,
        change_reason=payload.reason or f"Status updated to {sos.status.value}",
    )

    if sos.requester_id != current_user.id:
        create_notification(
            db,
            user_id=sos.requester_id,
            notification_type=NotificationType.ASSIGNMENT_UPDATE,
            title=f"SOS Update: {sos.request_code}",
            message=f"Your SOS request status changed to {sos.status.value}.",
            disaster_event_id=sos.disaster_event_id,
            sos_request_id=sos.id,
        )

    db.commit()
    return get_sos_request(db, sos_id=sos.id, current_user=current_user)
