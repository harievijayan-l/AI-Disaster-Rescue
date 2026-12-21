import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import verify_resource_ownership
from app.models import Notification, User, utc_now


def list_user_notifications(
    db: Session,
    *,
    current_user: User,
    unread_only: bool = False,
) -> list[Notification]:
    """Return notifications owned exclusively by current_user."""
    stmt = select(Notification).where(Notification.user_id == current_user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return list(db.scalars(stmt.order_by(Notification.created_at.desc())).all())


def mark_notification_read(
    db: Session,
    *,
    notification_id: uuid.UUID,
    current_user: User,
) -> Notification:
    """Mark a single notification as read after strict owner verification."""
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    verify_resource_ownership(current_user, notif.user_id)

    if not notif.is_read:
        notif.is_read = True
        notif.read_at = utc_now()
        db.commit()
        db.refresh(notif)
    return notif


def mark_all_notifications_read(db: Session, *, current_user: User) -> int:
    """Mark all unread notifications belonging to current_user as read."""
    now = utc_now()
    unread = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == current_user.id,
                Notification.is_read.is_(False),
            )
        ).all()
    )
    for item in unread:
        item.is_read = True
        item.read_at = now
    db.commit()
    return len(unread)
