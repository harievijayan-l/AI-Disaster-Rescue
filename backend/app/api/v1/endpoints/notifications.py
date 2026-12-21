import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.database.connection import get_db
from app.models import User
from app.schemas.rescue_assignment import NotificationMarkAllResponse, NotificationRead
from app.services import notification_service

router = APIRouter()


@router.get(
    "",
    response_model=list[NotificationRead],
    summary="List notifications belonging to the authenticated user",
)
def list_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationRead]:
    items = notification_service.list_user_notifications(
        db,
        current_user=current_user,
        unread_only=unread_only,
    )
    return [NotificationRead.model_validate(item) for item in items]


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark one of the current user's notifications as read",
)
def mark_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationRead:
    item = notification_service.mark_notification_read(
        db,
        notification_id=notification_id,
        current_user=current_user,
    )
    return NotificationRead.model_validate(item)


@router.post(
    "/read-all",
    response_model=NotificationMarkAllResponse,
    summary="Mark all unread notifications for the current user as read",
)
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationMarkAllResponse:
    updated_count = notification_service.mark_all_notifications_read(
        db,
        current_user=current_user,
    )
    return NotificationMarkAllResponse(updated_count=updated_count)
