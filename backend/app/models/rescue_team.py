from datetime import datetime
from decimal import Decimal
from enum import Enum
import json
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
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.location import Location
    from app.models.rescue_assignment import RescueAssignment
    from app.models.status_history import StatusHistory
    from app.models.user import User


class TeamSpecialization(str, Enum):
    """Primary operational specialty of a field rescue unit."""

    SEARCH_AND_RESCUE = "SEARCH_AND_RESCUE"
    MEDICAL = "MEDICAL"
    FIRE_SUPPRESSION = "FIRE_SUPPRESSION"
    WATER_RESCUE = "WATER_RESCUE"
    LOGISTICS = "LOGISTICS"
    AIR_SUPPORT = "AIR_SUPPORT"


class TeamStatus(str, Enum):
    """Operational availability of a field rescue unit."""

    AVAILABLE = "AVAILABLE"
    DEPLOYED = "DEPLOYED"
    OFF_DUTY = "OFF_DUTY"
    MAINTENANCE = "MAINTENANCE"


class RescueTeam(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized rescue team unit with leader, base staging location, and capacity."""

    __tablename__ = "rescue_teams"
    __table_args__ = (
        CheckConstraint("length(trim(team_code)) >= 3", name="team_code_min_length"),
        CheckConstraint("length(trim(name)) >= 2", name="name_min_length"),
        CheckConstraint("capacity >= 1", name="capacity_positive"),
        CheckConstraint(
            "active_members_count >= 0 AND active_members_count <= capacity",
            name="members_within_capacity",
        ),
        CheckConstraint(
            "current_latitude IS NULL OR (current_latitude >= -90.0 AND current_latitude <= 90.0)",
            name="current_latitude_range",
        ),
        CheckConstraint(
            "current_longitude IS NULL OR (current_longitude >= -180.0 AND current_longitude <= 180.0)",
            name="current_longitude_range",
        ),
        Index("ix_rescue_teams_status_specialization", "status", "specialization"),
        Index("ix_rescue_teams_leader_id", "leader_id"),
        Index("ix_rescue_teams_base_location_id", "base_location_id"),
    )

    team_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    specialization: Mapped[TeamSpecialization] = mapped_column(
        SAEnum(TeamSpecialization, name="team_specialization", native_enum=True),
        nullable=False,
    )
    status: Mapped[TeamStatus] = mapped_column(
        SAEnum(TeamStatus, name="team_status", native_enum=True),
        nullable=False,
        default=TeamStatus.AVAILABLE,
        server_default=TeamStatus.AVAILABLE.value,
    )
    leader_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    base_location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    capacity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=6,
        server_default=text("6"),
    )
    active_members_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    vehicle_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    contact_radio_channel: Mapped[str | None] = mapped_column(String(40), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(25), nullable=True)
    skills_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="[]",
        server_default=text("'[]'"),
    )
    equipment_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="[]",
        server_default=text("'[]'"),
    )
    current_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    current_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    location_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    leader: Mapped["User | None"] = relationship(
        "User",
        back_populates="led_teams",
        foreign_keys=[leader_id],
    )
    base_location: Mapped["Location | None"] = relationship(
        "Location",
        back_populates="rescue_teams",
    )
    assignments: Mapped[list["RescueAssignment"]] = relationship(
        "RescueAssignment",
        back_populates="rescue_team",
    )
    status_history: Mapped[list["StatusHistory"]] = relationship(
        "StatusHistory",
        back_populates="rescue_team",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @validates("team_code", "name")
    def validate_identifiers(self, key: str, value: str) -> str:
        """Trim and validate rescue team identifiers."""
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
        cleaned = value.strip()
        min_len = 3 if key == "team_code" else 2
        if len(cleaned) < min_len:
            raise ValueError(f"{key} must be at least {min_len} characters")
        return cleaned.upper() if key == "team_code" else cleaned

    @property
    def skills(self) -> list[str]:
        try:
            parsed = json.loads(self.skills_json or "[]")
            return [str(s) for s in parsed if isinstance(s, str)] if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @property
    def equipment(self) -> list[str]:
        try:
            parsed = json.loads(self.equipment_json or "[]")
            return [str(s) for s in parsed if isinstance(s, str)] if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []

    @validates("capacity")
    def validate_capacity(self, _key: str, value: int) -> int:
        """Ensure team capacity is at least 1."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("capacity must be >= 1")
        return value

    @validates("active_members_count")
    def validate_active_members(self, _key: str, value: int) -> int:
        """Ensure active member count is non-negative."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("active_members_count must be >= 0")
        return value
