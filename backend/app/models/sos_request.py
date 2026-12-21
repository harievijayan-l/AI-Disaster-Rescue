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
    Integer,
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
    from app.models.location import Location
    from app.models.notification import Notification
    from app.models.priority_assessment import PriorityAssessment
    from app.models.rescue_assignment import RescueAssignment
    from app.models.status_history import StatusHistory
    from app.models.user import User


class SOSUrgency(str, Enum):
    """Urgency grading for incoming citizen or sensor SOS requests."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SOSStatus(str, Enum):
    """Lifecycle states of an SOS distress request."""

    PENDING = "PENDING"
    TRIAGED = "TRIAGED"
    DISPATCHED = "DISPATCHED"
    IN_PROGRESS = "IN_PROGRESS"
    RESCUED = "RESCUED"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class SOSRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Emergency distress request submitted by an authenticated citizen or responder."""

    __tablename__ = "sos_requests"
    __table_args__ = (
        CheckConstraint("length(trim(request_code)) >= 3", name="request_code_min_length"),
        CheckConstraint("length(trim(emergency_type)) >= 2", name="emergency_type_min_length"),
        CheckConstraint("length(trim(description)) >= 5", name="description_min_length"),
        CheckConstraint("people_count >= 1 AND people_count <= 10000", name="people_count_range"),
        CheckConstraint("priority_score >= 0 AND priority_score <= 100", name="priority_score_range"),
        Index("ix_sos_requests_status_urgency", "status", "urgency"),
        Index("ix_sos_requests_requester_id", "requester_id"),
        Index("ix_sos_requests_disaster_event_id", "disaster_event_id"),
        Index("ix_sos_requests_location_id", "location_id"),
        Index("ix_sos_requests_created_at", "created_at"),
    )

    request_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    requester_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    disaster_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("disaster_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("locations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    emergency_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    people_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    urgency: Mapped[SOSUrgency] = mapped_column(
        SAEnum(SOSUrgency, name="sos_urgency", native_enum=True),
        nullable=False,
        default=SOSUrgency.HIGH,
        server_default=SOSUrgency.HIGH.value,
    )
    status: Mapped[SOSStatus] = mapped_column(
        SAEnum(SOSStatus, name="sos_status", native_enum=True),
        nullable=False,
        default=SOSStatus.PENDING,
        server_default=SOSStatus.PENDING.value,
    )
    priority_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=50,
        server_default=text("50"),
    )
    contact_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    trapped_indoors: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    medical_assistance_needed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    requester: Mapped["User"] = relationship(
        "User",
        back_populates="sos_requests",
        foreign_keys=[requester_id],
    )
    disaster_event: Mapped["DisasterEvent | None"] = relationship(
        "DisasterEvent",
        back_populates="sos_requests",
    )
    location: Mapped["Location"] = relationship(
        "Location",
        back_populates="sos_requests",
    )
    rescue_assignments: Mapped[list["RescueAssignment"]] = relationship(
        "RescueAssignment",
        back_populates="sos_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    status_history: Mapped[list["StatusHistory"]] = relationship(
        "StatusHistory",
        back_populates="sos_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="sos_request",
    )
    priority_assessments: Mapped[list["PriorityAssessment"]] = relationship(
        "PriorityAssessment",
        back_populates="sos_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @validates("request_code", "emergency_type", "description")
    def validate_text(self, key: str, value: str) -> str:
        """Trim and validate SOS text fields."""
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
        cleaned = value.strip()
        min_len = 5 if key == "description" else (3 if key == "request_code" else 2)
        if len(cleaned) < min_len:
            raise ValueError(f"{key} must be at least {min_len} characters")
        return cleaned.upper() if key == "request_code" else cleaned

    @validates("people_count")
    def validate_people_count(self, _key: str, value: int) -> int:
        """Enforce positive headcount within domain limits."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > 10000:
            raise ValueError("people_count must be between 1 and 10000")
        return value

    @validates("priority_score")
    def validate_priority_score(self, _key: str, value: int) -> int:
        """Enforce 0..100 dispatch triage score."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 100:
            raise ValueError("priority_score must be between 0 and 100")
        return value
