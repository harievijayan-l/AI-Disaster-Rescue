from enum import Enum
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
    from app.models.sos_request import SOSRequest
    from app.models.user import User


class PriorityCategory(str, Enum):
    """Canonical four-tier emergency prioritization categories."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


PRIORITY_CATEGORY_RANK: dict[PriorityCategory, int] = {
    PriorityCategory.CRITICAL: 0,
    PriorityCategory.HIGH: 1,
    PriorityCategory.MEDIUM: 2,
    PriorityCategory.LOW: 3,
}


class PriorityAssessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Auditable record of explainable AI-assisted priority scoring and officer overrides."""

    __tablename__ = "priority_assessments"
    __table_args__ = (
        CheckConstraint(
            "priority_score >= 0 AND priority_score <= 100",
            name="priority_score_range",
        ),
        CheckConstraint(
            "is_override = false OR (override_reason IS NOT NULL AND length(trim(override_reason)) >= 5)",
            name="override_requires_reason",
        ),
        Index("ix_priority_assessments_sos_created", "sos_request_id", "created_at"),
        Index("ix_priority_assessments_category_score", "priority_category", "priority_score"),
        Index("ix_priority_assessments_is_override", "is_override"),
        Index("ix_priority_assessments_overridden_by_id", "overridden_by_id"),
    )

    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="CASCADE"),
        nullable=False,
    )
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False)
    priority_category: Mapped[PriorityCategory] = mapped_column(
        SAEnum(PriorityCategory, name="priority_category", native_enum=True),
        nullable=False,
    )
    ai_predicted_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    ai_model_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    ai_model_scores_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_used_fallback: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    fallback_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reasons_json: Mapped[str] = mapped_column(Text, nullable=False)
    factor_breakdown_json: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(String(255), nullable=False)
    is_override: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    overridden_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    sos_request: Mapped["SOSRequest"] = relationship(
        "SOSRequest",
        back_populates="priority_assessments",
    )
    overridden_by: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[overridden_by_id],
    )

    @validates("priority_score")
    def validate_score(self, _key: str, value: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 100:
            raise ValueError("priority_score must be an integer between 0 and 100")
        return value

    @validates("override_reason")
    def validate_override_reason(self, _key: str, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None
