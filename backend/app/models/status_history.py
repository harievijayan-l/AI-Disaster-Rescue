from enum import Enum
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import CheckConstraint, Enum as SAEnum, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.rescue_assignment import RescueAssignment
    from app.models.rescue_team import RescueTeam
    from app.models.sos_request import SOSRequest
    from app.models.user import User


class TrackedEntityType(str, Enum):
    """Supported entities tracked by the immutable status audit trail."""

    DISASTER_EVENT = "DISASTER_EVENT"
    SOS_REQUEST = "SOS_REQUEST"
    RESCUE_TEAM = "RESCUE_TEAM"
    RESCUE_ASSIGNMENT = "RESCUE_ASSIGNMENT"


class StatusHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Referentially-enforced status transition log using an exclusive FK arc."""

    __tablename__ = "status_history"
    __table_args__ = (
        CheckConstraint("length(trim(new_status)) >= 2", name="new_status_min_length"),
        CheckConstraint(
            "((CASE WHEN disaster_event_id IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN sos_request_id IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN rescue_team_id IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN rescue_assignment_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
            name="exactly_one_target_entity",
        ),
        CheckConstraint(
            "(entity_type = 'DISASTER_EVENT' AND disaster_event_id IS NOT NULL) OR "
            "(entity_type = 'SOS_REQUEST' AND sos_request_id IS NOT NULL) OR "
            "(entity_type = 'RESCUE_TEAM' AND rescue_team_id IS NOT NULL) OR "
            "(entity_type = 'RESCUE_ASSIGNMENT' AND rescue_assignment_id IS NOT NULL)",
            name="entity_type_matches_fk",
        ),
        Index("ix_status_history_entity_created", "entity_type", "created_at"),
        Index("ix_status_history_disaster_event_id", "disaster_event_id"),
        Index("ix_status_history_sos_request_id", "sos_request_id"),
        Index("ix_status_history_rescue_team_id", "rescue_team_id"),
        Index("ix_status_history_rescue_assignment_id", "rescue_assignment_id"),
        Index("ix_status_history_changed_by_id", "changed_by_id"),
    )

    entity_type: Mapped[TrackedEntityType] = mapped_column(
        SAEnum(TrackedEntityType, name="tracked_entity_type", native_enum=True),
        nullable=False,
    )
    disaster_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("disaster_events.id", ondelete="CASCADE"),
        nullable=True,
    )
    sos_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="CASCADE"),
        nullable=True,
    )
    rescue_team_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("rescue_teams.id", ondelete="CASCADE"),
        nullable=True,
    )
    rescue_assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("rescue_assignments.id", ondelete="CASCADE"),
        nullable=True,
    )
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    disaster_event: Mapped["DisasterEvent | None"] = relationship(
        "DisasterEvent",
        back_populates="status_history",
    )
    sos_request: Mapped["SOSRequest | None"] = relationship(
        "SOSRequest",
        back_populates="status_history",
    )
    rescue_team: Mapped["RescueTeam | None"] = relationship(
        "RescueTeam",
        back_populates="status_history",
    )
    rescue_assignment: Mapped["RescueAssignment | None"] = relationship(
        "RescueAssignment",
        back_populates="status_history",
    )
    changed_by: Mapped["User | None"] = relationship(
        "User",
        back_populates="status_changes",
        foreign_keys=[changed_by_id],
    )

    @validates("new_status")
    def validate_new_status(self, _key: str, value: str) -> str:
        """Trim and validate new_status string."""
        if not isinstance(value, str) or len(value.strip()) < 2:
            raise ValueError("new_status must be at least 2 characters")
        return value.strip()
