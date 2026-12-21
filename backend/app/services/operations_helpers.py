import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Location,
    Notification,
    NotificationChannel,
    NotificationType,
    StatusHistory,
    TrackedEntityType,
    User,
    UserRole,
    utc_now,
)
from app.schemas.location import LocationCreate


def generate_entity_code(prefix: str) -> str:
    """Generate a collision-resistant human-readable operational tracking code."""
    year = utc_now().year
    suffix = secrets.token_hex(3).upper()
    return f"{prefix}-{year}-{suffix}"


def resolve_or_create_location(
    db: Session,
    *,
    location_id: uuid.UUID | None,
    location_data: LocationCreate | None,
) -> Location:
    """Look up an existing normalized Location or persist a newly submitted one."""
    if location_id is not None:
        existing = db.get(Location, location_id)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced location was not found",
            )
        return existing

    if location_data is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Either location_id or inline location details must be provided",
        )

    location = Location(**location_data.model_dump())
    db.add(location)
    db.flush()
    return location


def record_status_history(
    db: Session,
    *,
    entity_type: TrackedEntityType,
    entity_id: uuid.UUID,
    changed_by_id: uuid.UUID | None,
    previous_status: str | None,
    new_status: str,
    change_reason: str | None = None,
) -> StatusHistory:
    """Append an entry into the referentially enforced status_history audit table."""
    fk_column_map = {
        TrackedEntityType.DISASTER_EVENT: "disaster_event_id",
        TrackedEntityType.SOS_REQUEST: "sos_request_id",
        TrackedEntityType.RESCUE_TEAM: "rescue_team_id",
        TrackedEntityType.RESCUE_ASSIGNMENT: "rescue_assignment_id",
    }
    entry_kwargs = {
        "entity_type": entity_type,
        "changed_by_id": changed_by_id,
        "previous_status": previous_status,
        "new_status": new_status,
        "change_reason": change_reason,
        fk_column_map[entity_type]: entity_id,
    }
    entry = StatusHistory(**entry_kwargs)
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    user_id: uuid.UUID,
    notification_type: NotificationType,
    title: str,
    message: str,
    channel: NotificationChannel = NotificationChannel.IN_APP,
    disaster_event_id: uuid.UUID | None = None,
    sos_request_id: uuid.UUID | None = None,
    rescue_assignment_id: uuid.UUID | None = None,
) -> Notification:
    """Create a user-targeted unread notification record."""
    notif = Notification(
        user_id=user_id,
        disaster_event_id=disaster_event_id,
        sos_request_id=sos_request_id,
        rescue_assignment_id=rescue_assignment_id,
        notification_type=notification_type,
        channel=channel,
        title=title,
        message=message,
        is_read=False,
        read_at=None,
    )
    db.add(notif)
    return notif


def notify_active_officers(
    db: Session,
    *,
    notification_type: NotificationType,
    title: str,
    message: str,
    exclude_user_id: uuid.UUID | None = None,
    disaster_event_id: uuid.UUID | None = None,
    sos_request_id: uuid.UUID | None = None,
) -> None:
    """Fan out an alert notification to all active Disaster Management Officers."""
    stmt = select(User.id).where(User.role == UserRole.OFFICER, User.is_active.is_(True))
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)

    for officer_id in db.scalars(stmt).all():
        create_notification(
            db,
            user_id=officer_id,
            notification_type=notification_type,
            title=title,
            message=message,
            disaster_event_id=disaster_event_id,
            sos_request_id=sos_request_id,
        )
