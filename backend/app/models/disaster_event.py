from datetime import datetime
from decimal import Decimal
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
    Numeric,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.location import Location
    from app.models.notification import Notification
    from app.models.rescue_assignment import RescueAssignment
    from app.models.sos_request import SOSRequest
    from app.models.status_history import StatusHistory
    from app.models.user import User


class DisasterType(str, Enum):
    """Canonical hazard classifications for reported disaster events."""

    FLOOD = "FLOOD"
    EARTHQUAKE = "EARTHQUAKE"
    FIRE = "FIRE"
    CYCLONE = "CYCLONE"
    LANDSLIDE = "LANDSLIDE"
    INDUSTRIAL = "INDUSTRIAL"
    MEDICAL_EMERGENCY = "MEDICAL_EMERGENCY"
    OTHER = "OTHER"


class SeverityLevel(str, Enum):
    """Operational severity scale for disaster incidents."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class DisasterStatus(str, Enum):
    """Lifecycle states of a disaster event."""

    REPORTED = "REPORTED"
    VERIFIED = "VERIFIED"
    ACTIVE = "ACTIVE"
    CONTAINED = "CONTAINED"
    RESOLVED = "RESOLVED"
    FALSE_ALARM = "FALSE_ALARM"


class DisasterEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized disaster event anchored to a location and verifying officer."""

    __tablename__ = "disaster_events"
    __table_args__ = (
        CheckConstraint("length(trim(event_code)) >= 3", name="event_code_min_length"),
        CheckConstraint("length(trim(title)) >= 3", name="title_min_length"),
        CheckConstraint("length(trim(description)) >= 5", name="description_min_length"),
        CheckConstraint(
            "affected_population_estimate >= 0",
            name="affected_population_non_negative",
        ),
        CheckConstraint(
            "impact_radius_km IS NULL OR impact_radius_km > 0",
            name="impact_radius_positive",
        ),
        CheckConstraint(
            "verified_at IS NULL OR is_verified = true",
            name="verified_at_requires_verified",
        ),
        Index("ix_disaster_events_status_severity", "status", "severity"),
        Index("ix_disaster_events_type", "disaster_type"),
        Index("ix_disaster_events_location_id", "location_id"),
        Index("ix_disaster_events_reported_by_id", "reported_by_id"),
        Index("ix_disaster_events_occurred_at", "occurred_at"),
    )

    event_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    disaster_type: Mapped[DisasterType] = mapped_column(
        SAEnum(DisasterType, name="disaster_type", native_enum=True),
        nullable=False,
    )
    severity: Mapped[SeverityLevel] = mapped_column(
        SAEnum(SeverityLevel, name="severity_level", native_enum=True),
        nullable=False,
        default=SeverityLevel.MEDIUM,
        server_default=SeverityLevel.MEDIUM.value,
    )
    status: Mapped[DisasterStatus] = mapped_column(
        SAEnum(DisasterStatus, name="disaster_status", native_enum=True),
        nullable=False,
        default=DisasterStatus.REPORTED,
        server_default=DisasterStatus.REPORTED.value,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("locations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reported_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    affected_population_estimate: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    impact_radius_km: Mapped[Decimal | None] = mapped_column(Numeric(7, 2), nullable=True)
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    location: Mapped["Location"] = relationship(
        "Location",
        back_populates="disaster_events",
    )
    reported_by: Mapped["User | None"] = relationship(
        "User",
        back_populates="reported_disasters",
        foreign_keys=[reported_by_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        "User",
        back_populates="verified_disasters",
        foreign_keys=[verified_by_id],
    )
    sos_requests: Mapped[list["SOSRequest"]] = relationship(
        "SOSRequest",
        back_populates="disaster_event",
    )
    rescue_assignments: Mapped[list["RescueAssignment"]] = relationship(
        "RescueAssignment",
        back_populates="disaster_event",
    )
    status_history: Mapped[list["StatusHistory"]] = relationship(
        "StatusHistory",
        back_populates="disaster_event",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="disaster_event",
    )

    @validates("event_code", "title", "description")
    def validate_text_fields(self, key: str, value: str) -> str:
        """Trim and verify minimum lengths for event text fields."""
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
        cleaned = value.strip()
        min_len = 5 if key == "description" else 3
        if len(cleaned) < min_len:
            raise ValueError(f"{key} must be at least {min_len} characters")
        return cleaned.upper() if key == "event_code" else cleaned

    @validates("affected_population_estimate")
    def validate_affected_population(self, _key: str, value: int) -> int:
        """Ensure affected population estimate is zero or positive."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("affected_population_estimate must be >= 0")
        return value
