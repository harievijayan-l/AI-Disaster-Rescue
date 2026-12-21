"""Software-level offline communication simulation API (no hardware LoRa/ESP32 claims)."""

from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.database.connection import get_db
from app.models import (
    NotificationType,
    OfflineMessage,
    OfflineMessageStatus,
    User,
    UserRole,
    utc_now,
)
from app.services.operations_helpers import notify_active_officers, publish_pending_notifications

router = APIRouter()


class OfflineMessageSyncRequest(BaseModel):
    client_message_id: str = Field(..., min_length=6, max_length=80)
    message_type: str = Field(default="SOS_STATUS", min_length=2, max_length=40)
    subject: str = Field(..., min_length=2, max_length=160)
    body: str = Field(..., min_length=2, max_length=2000)
    retry_count: int = Field(default=0, ge=0, le=100)
    queued_at: datetime | None = None


class OfflineMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    client_message_id: str
    sender_id: uuid.UUID
    message_type: str
    subject: str
    body: str
    status: OfflineMessageStatus
    retry_count: int
    queued_at: datetime
    delivered_at: datetime | None = None
    created_at: datetime
    duplicate: bool = False
    simulation_mode: bool = True


@router.get(
    "/messages",
    response_model=list[OfflineMessageRead],
    summary="List synced offline simulation messages (own for citizen/rescue; all for officer/admin)",
)
def list_offline_messages(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OfflineMessageRead]:
    stmt = select(OfflineMessage)
    if current_user.role not in (UserRole.ADMIN, UserRole.OFFICER):
        stmt = stmt.where(OfflineMessage.sender_id == current_user.id)
    rows = db.scalars(stmt.order_by(OfflineMessage.created_at.desc())).all()
    return [OfflineMessageRead.model_validate(row) for row in rows]


@router.post(
    "/sync",
    response_model=OfflineMessageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Sync a queued offline message with idempotency deduplication (software simulation)",
)
def sync_offline_message(
    payload: OfflineMessageSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OfflineMessageRead:
    msg_key = payload.client_message_id.strip()
    existing = db.scalar(
        select(OfflineMessage).where(OfflineMessage.client_message_id == msg_key)
    )
    if existing is not None:
        result = OfflineMessageRead.model_validate(existing)
        result.duplicate = True
        return result

    now = utc_now()
    record = OfflineMessage(
        client_message_id=msg_key,
        sender_id=current_user.id,
        message_type=payload.message_type.strip().upper(),
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        status=OfflineMessageStatus.DELIVERED,
        retry_count=payload.retry_count,
        queued_at=payload.queued_at or now,
        delivered_at=now,
    )
    db.add(record)
    db.flush()

    notify_active_officers(
        db,
        notification_type=NotificationType.SYSTEM_NOTICE,
        title=f"Offline Queue Synced: {record.subject}",
        message=f"[Simulated offline relay] {record.body[:180]}",
        exclude_user_id=current_user.id,
    )
    db.commit()
    db.refresh(record)
    publish_pending_notifications(db)
    return OfflineMessageRead.model_validate(record)
