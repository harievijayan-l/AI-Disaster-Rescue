import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    DisasterEvent,
    DisasterStatus,
    DisasterType,
    Location,
    NotificationType,
    SeverityLevel,
    StatusHistory,
    TrackedEntityType,
    User,
    UserRole,
    utc_now,
)
from app.schemas.disaster_event import (
    DisasterEventCreate,
    DisasterEventStatusUpdate,
    DisasterEventVerifyRequest,
)
from app.services.operations_helpers import (
    create_notification,
    generate_entity_code,
    notify_active_officers,
    record_status_history,
    resolve_or_create_location,
)


def create_disaster_event(
    db: Session,
    *,
    current_user: User,
    payload: DisasterEventCreate,
) -> DisasterEvent:
    """Create a disaster event report, always starting unverified until Officer verification."""
    location = resolve_or_create_location(
        db,
        location_id=payload.location_id,
        location_data=payload.location,
    )

    event = DisasterEvent(
        event_code=generate_entity_code("EVT"),
        title=payload.title,
        description=payload.description,
        disaster_type=payload.disaster_type,
        severity=payload.severity,
        status=DisasterStatus.REPORTED,
        location_id=location.id,
        reported_by_id=current_user.id,
        verified_by_id=None,
        affected_population_estimate=payload.affected_population_estimate,
        impact_radius_km=payload.impact_radius_km,
        is_verified=False,
        occurred_at=payload.occurred_at or utc_now(),
        verified_at=None,
    )
    db.add(event)
    db.flush()

    record_status_history(
        db,
        entity_type=TrackedEntityType.DISASTER_EVENT,
        entity_id=event.id,
        changed_by_id=current_user.id,
        previous_status=None,
        new_status=DisasterStatus.REPORTED.value,
        change_reason="Disaster report submitted",
    )
    notify_active_officers(
        db,
        notification_type=NotificationType.SYSTEM_NOTICE,
        title=f"New Disaster Report: {event.event_code}",
        message=f"{event.title} ({event.disaster_type.value}, {event.severity.value}) reported in {location.city}.",
        exclude_user_id=current_user.id,
        disaster_event_id=event.id,
    )
    db.commit()
    return get_disaster_event(db, event_id=event.id, current_user=current_user)


def list_disaster_events(
    db: Session,
    *,
    current_user: User,
    status_filter: DisasterStatus | None = None,
    severity_filter: SeverityLevel | None = None,
    disaster_type_filter: DisasterType | None = None,
    city: str | None = None,
    search: str | None = None,
) -> list[DisasterEvent]:
    """List disaster events scoped by role visibility and optional filters."""
    stmt = (
        select(DisasterEvent)
        .join(DisasterEvent.location)
        .options(joinedload(DisasterEvent.location))
    )

    if current_user.role == UserRole.CITIZEN:
        stmt = stmt.where(
            or_(
                DisasterEvent.is_verified.is_(True),
                DisasterEvent.reported_by_id == current_user.id,
            )
        )
    elif current_user.role == UserRole.RESCUE_MEMBER:
        stmt = stmt.where(DisasterEvent.is_verified.is_(True))

    if status_filter is not None:
        stmt = stmt.where(DisasterEvent.status == status_filter)
    if severity_filter is not None:
        stmt = stmt.where(DisasterEvent.severity == severity_filter)
    if disaster_type_filter is not None:
        stmt = stmt.where(DisasterEvent.disaster_type == disaster_type_filter)
    if city and city.strip():
        stmt = stmt.where(Location.city.ilike(f"%{city.strip()}%"))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                DisasterEvent.title.ilike(pattern),
                DisasterEvent.event_code.ilike(pattern),
                DisasterEvent.description.ilike(pattern),
            )
        )

    return list(db.scalars(stmt.order_by(DisasterEvent.occurred_at.desc())).all())


def get_disaster_event(
    db: Session,
    *,
    event_id: uuid.UUID,
    current_user: User,
) -> DisasterEvent:
    """Fetch a disaster event with location and audit trail, enforcing visibility rules."""
    stmt = (
        select(DisasterEvent)
        .where(DisasterEvent.id == event_id)
        .options(
            joinedload(DisasterEvent.location),
            joinedload(DisasterEvent.status_history),
        )
    )
    event = db.scalars(stmt).unique().one_or_none()
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Disaster event not found",
        )

    if current_user.role == UserRole.CITIZEN and not event.is_verified:
        if event.reported_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: unverified citizen report belongs to another user",
            )
    elif current_user.role == UserRole.RESCUE_MEMBER and not event.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: disaster event is pending officer verification",
        )

    event.status_history.sort(key=lambda item: item.created_at)
    return event


def verify_disaster_event(
    db: Session,
    *,
    event_id: uuid.UUID,
    officer_user: User,
    payload: DisasterEventVerifyRequest,
) -> DisasterEvent:
    """Verify or mark false-alarm on a disaster report (Officer/Admin only)."""
    event = db.get(DisasterEvent, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Disaster event not found",
        )

    previous_status = event.status.value
    now = utc_now()
    event.is_verified = payload.is_verified

    if payload.is_verified:
        event.verified_by_id = officer_user.id
        event.verified_at = now
        event.status = payload.status or DisasterStatus.VERIFIED
        event.resolved_at = now if event.status == DisasterStatus.RESOLVED else None
    else:
        event.verified_by_id = None
        event.verified_at = None
        event.status = payload.status or DisasterStatus.FALSE_ALARM
        event.resolved_at = now

    if payload.severity is not None:
        event.severity = payload.severity
    if payload.affected_population_estimate is not None:
        event.affected_population_estimate = payload.affected_population_estimate

    record_status_history(
        db,
        entity_type=TrackedEntityType.DISASTER_EVENT,
        entity_id=event.id,
        changed_by_id=officer_user.id,
        previous_status=previous_status,
        new_status=event.status.value,
        change_reason=payload.notes or ("Verified by command officer" if payload.is_verified else "Marked unverified/false alarm"),
    )

    if event.reported_by_id and event.reported_by_id != officer_user.id:
        create_notification(
            db,
            user_id=event.reported_by_id,
            notification_type=NotificationType.DISASTER_VERIFIED,
            title=f"Disaster Report Update: {event.event_code}",
            message=f"Your report '{event.title}' status is now {event.status.value}.",
            disaster_event_id=event.id,
        )

    db.commit()
    return get_disaster_event(db, event_id=event.id, current_user=officer_user)


def update_disaster_status(
    db: Session,
    *,
    event_id: uuid.UUID,
    officer_user: User,
    payload: DisasterEventStatusUpdate,
) -> DisasterEvent:
    """Transition an ongoing disaster event lifecycle state."""
    event = db.get(DisasterEvent, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Disaster event not found",
        )

    previous_status = event.status.value
    event.status = payload.status
    if payload.severity is not None:
        event.severity = payload.severity

    if payload.status in (DisasterStatus.RESOLVED, DisasterStatus.FALSE_ALARM):
        event.resolved_at = event.resolved_at or utc_now()
    else:
        event.resolved_at = None

    if payload.status in (DisasterStatus.ACTIVE, DisasterStatus.CONTAINED, DisasterStatus.RESOLVED) and not event.is_verified:
        event.is_verified = True
        event.verified_by_id = officer_user.id
        event.verified_at = utc_now()

    record_status_history(
        db,
        entity_type=TrackedEntityType.DISASTER_EVENT,
        entity_id=event.id,
        changed_by_id=officer_user.id,
        previous_status=previous_status,
        new_status=event.status.value,
        change_reason=payload.reason or f"Status transitioned to {event.status.value}",
    )

    db.commit()
    return get_disaster_event(db, event_id=event.id, current_user=officer_user)
