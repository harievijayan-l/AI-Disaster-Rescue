"""Software-level offline communication simulation queue persistence model."""

from datetime import datetime
from enum import Enum
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class OfflineMessageStatus(str, Enum):
    PENDING = "PENDING"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"


class OfflineMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted software-simulated offline message record with idempotency key."""

    __tablename__ = "offline_messages"
    __table_args__ = (
        CheckConstraint("length(trim(client_message_id)) >= 6", name="client_msg_id_min_length"),
        CheckConstraint("retry_count >= 0", name="retry_count_non_negative"),
        Index("ix_offline_messages_sender_created", "sender_id", "created_at"),
        Index("ix_offline_messages_status", "status"),
    )

    client_message_id: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    sender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    message_type: Mapped[str] = mapped_column(String(40), nullable=False, default="SOS_STATUS")
    subject: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[OfflineMessageStatus] = mapped_column(
        SAEnum(OfflineMessageStatus, name="offline_message_status", native_enum=True),
        nullable=False,
        default=OfflineMessageStatus.DELIVERED,
        server_default=OfflineMessageStatus.DELIVERED.value,
    )
    retry_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
