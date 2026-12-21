from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING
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
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.notification import Notification
    from app.models.rescue_team import RescueTeam
    from app.models.sos_request import SOSRequest
    from app.models.status_history import StatusHistory
    from app.models.user import User


class AssignmentStatus(str, Enum):
    """Mission execution lifecycle states for rescue team dispatches."""

    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"
    ACCEPTED = "ACCEPTED"
    EN_ROUTE = "EN_ROUTE"
    ON_SITE = "ON_SITE"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"
    CANCELLED = "CANCELLED"


class RescueAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Junction entity dispatching a rescue team to an SOS request and disaster event."""

    __tablename__ = "rescue_assignments"
    __table_args__ = (
        UniqueConstraint("sos_request_id", "rescue_team_id", name="uq_rescue_assignments_sos_team"),
        CheckConstraint("length(trim(assignment_code)) >= 3", name="assignment_code_min_length"),
        CheckConstraint("priority_rank >= 1", name="priority_rank_positive"),
        CheckConstraint("people_rescued >= 0", name="people_rescued_non_negative"),
        CheckConstraint(
            "completed_at IS NULL OR status IN ('COMPLETED', 'ABORTED', 'CANCELLED')",
            name="completed_at_terminal_status",
        ),
        CheckConstraint(
            "status != 'CANCELLED' OR (cancellation_reason IS NOT NULL AND length(trim(cancellation_reason)) >= 5)",
            name="cancelled_requires_reason",
        ),
        Index("ix_rescue_assignments_status", "status"),
        Index("ix_rescue_assignments_sos_request_id", "sos_request_id"),
        Index("ix_rescue_assignments_rescue_team_id", "rescue_team_id"),
        Index("ix_rescue_assignments_disaster_event_id", "disaster_event_id"),
        Index("ix_rescue_assignments_assigned_by_id", "assigned_by_id"),
    )

    assignment_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="CASCADE"),
        nullable=False,
    )
    rescue_team_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("rescue_teams.id", ondelete="RESTRICT"),
        nullable=False,
    )
    disaster_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("disaster_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[AssignmentStatus] = mapped_column(
        SAEnum(AssignmentStatus, name="assignment_status", native_enum=True),
        nullable=False,
        default=AssignmentStatus.ASSIGNED,
        server_default=AssignmentStatus.ASSIGNED.value,
    )
    priority_rank: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    completion_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    people_rescued: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    dispatched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    sos_request: Mapped["SOSRequest"] = relationship(
        "SOSRequest",
        back_populates="rescue_assignments",
    )
    rescue_team: Mapped["RescueTeam"] = relationship(
        "RescueTeam",
        back_populates="assignments",
    )
    disaster_event: Mapped["DisasterEvent | None"] = relationship(
        "DisasterEvent",
        back_populates="rescue_assignments",
    )
    assigned_by: Mapped["User | None"] = relationship(
        "User",
        back_populates="assigned_dispatches",
        foreign_keys=[assigned_by_id],
    )
    status_history: Mapped[list["StatusHistory"]] = relationship(
        "StatusHistory",
        back_populates="rescue_assignment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="rescue_assignment",
    )

    @validates("assignment_code")
    def validate_assignment_code(self, _key: str, value: str) -> str:
        """Trim and uppercase mission assignment code."""
        if not isinstance(value, str) or len(value.strip()) < 3:
            raise ValueError("assignment_code must be at least 3 characters")
        return value.strip().upper()

    @validates("priority_rank")
    def validate_priority_rank(self, _key: str, value: int) -> int:
        """Ensure mission priority rank is positive."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("priority_rank must be >= 1")
        return value

    @validates("people_rescued")
    def validate_people_rescued(self, _key: str, value: int) -> int:
        """Ensure rescued count is non-negative."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("people_rescued must be >= 0")
        return value
