from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.rescue_assignment import RescueAssignment
    from app.models.sos_request import SOSRequest
    from app.models.user import User


class NotificationType(str, Enum):
    """Alert and coordination notification categories."""

    SOS_ALERT = "SOS_ALERT"
    ASSIGNMENT_UPDATE = "ASSIGNMENT_UPDATE"
    DISASTER_VERIFIED = "DISASTER_VERIFIED"
    RESCUE_COMPLETED = "RESCUE_COMPLETED"
    SYSTEM_NOTICE = "SYSTEM_NOTICE"


class NotificationChannel(str, Enum):
    """Supported delivery channels for notifications."""

    IN_APP = "IN_APP"
    EMAIL = "EMAIL"
    SMS = "SMS"
    PUSH = "PUSH"


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-targeted operational notification linked to disaster workflows."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("length(trim(title)) >= 2", name="title_min_length"),
        CheckConstraint("length(trim(message)) >= 2", name="message_min_length"),
        CheckConstraint(
            "(is_read = false AND read_at IS NULL) OR (is_read = true AND read_at IS NOT NULL)",
            name="read_state_consistency",
        ),
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
        Index("ix_notifications_type", "notification_type"),
        Index("ix_notifications_sos_request_id", "sos_request_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    disaster_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("disaster_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    sos_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    rescue_assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("rescue_assignments.id", ondelete="SET NULL"),
        nullable=True,
    )
    notification_type: Mapped[NotificationType] = mapped_column(
        SAEnum(NotificationType, name="notification_type", native_enum=True),
        nullable=False,
    )
    channel: Mapped[NotificationChannel] = mapped_column(
        SAEnum(NotificationChannel, name="notification_channel", native_enum=True),
        nullable=False,
        default=NotificationChannel.IN_APP,
        server_default=NotificationChannel.IN_APP.value,
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(
        "User",
        back_populates="notifications",
    )
    disaster_event: Mapped["DisasterEvent | None"] = relationship(
        "DisasterEvent",
        back_populates="notifications",
    )
    sos_request: Mapped["SOSRequest | None"] = relationship(
        "SOSRequest",
        back_populates="notifications",
    )
    rescue_assignment: Mapped["RescueAssignment | None"] = relationship(
        "RescueAssignment",
        back_populates="notifications",
    )

    @validates("title", "message")
    def validate_content(self, key: str, value: str) -> str:
        """Trim and validate notification title and message."""
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError(f"{key} must be at least 2 characters")
        return cleaned
