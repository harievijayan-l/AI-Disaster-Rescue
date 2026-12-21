from enum import Enum
import re
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum as SAEnum,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.notification import Notification
    from app.models.refresh_token import RefreshToken
    from app.models.rescue_assignment import RescueAssignment
    from app.models.rescue_team import RescueTeam
    from app.models.sos_request import SOSRequest
    from app.models.status_history import StatusHistory

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_REGEX = re.compile(r"^[+0-9()\-\s]{7,20}$")
ARGON2_HASH_PREFIXES = ("$argon2id$", "$argon2i$", "$argon2d$")


class UserRole(str, Enum):
    """Canonical authorization roles across the disaster rescue platform."""

    ADMIN = "ADMIN"
    OFFICER = "OFFICER"
    RESCUE_MEMBER = "RESCUE_MEMBER"
    CITIZEN = "CITIZEN"


PUBLIC_REGISTRATION_ROLES: frozenset[UserRole] = frozenset(
    {UserRole.CITIZEN, UserRole.RESCUE_MEMBER}
)


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """PostgreSQL-backed user account model with strict integrity constraints."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("length(trim(full_name)) >= 2", name="full_name_min_length"),
        CheckConstraint(
            "email = lower(trim(email)) AND email LIKE '%_@_%._%'",
            name="email_normalized_and_valid",
        ),
        CheckConstraint(
            "hashed_password LIKE '$argon2%'",
            name="hashed_password_argon2_format",
        ),
        CheckConstraint("token_version >= 1", name="token_version_positive"),
        CheckConstraint(
            "phone_number IS NULL OR length(trim(phone_number)) >= 7",
            name="phone_number_min_length",
        ),
        Index("ix_users_role_active", "role", "is_active"),
    )

    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, name="user_role", native_enum=True),
        nullable=False,
        default=UserRole.CITIZEN,
        server_default=UserRole.CITIZEN.value,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    token_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )

    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    reported_disasters: Mapped[list["DisasterEvent"]] = relationship(
        "DisasterEvent",
        back_populates="reported_by",
        foreign_keys="DisasterEvent.reported_by_id",
    )
    verified_disasters: Mapped[list["DisasterEvent"]] = relationship(
        "DisasterEvent",
        back_populates="verified_by",
        foreign_keys="DisasterEvent.verified_by_id",
    )
    sos_requests: Mapped[list["SOSRequest"]] = relationship(
        "SOSRequest",
        back_populates="requester",
        foreign_keys="SOSRequest.requester_id",
    )
    led_teams: Mapped[list["RescueTeam"]] = relationship(
        "RescueTeam",
        back_populates="leader",
        foreign_keys="RescueTeam.leader_id",
    )
    assigned_dispatches: Mapped[list["RescueAssignment"]] = relationship(
        "RescueAssignment",
        back_populates="assigned_by",
        foreign_keys="RescueAssignment.assigned_by_id",
    )
    status_changes: Mapped[list["StatusHistory"]] = relationship(
        "StatusHistory",
        back_populates="changed_by",
        foreign_keys="StatusHistory.changed_by_id",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @validates("full_name")
    def validate_full_name(self, _key: str, value: str) -> str:
        """Trim and validate full_name length."""
        if not isinstance(value, str):
            raise ValueError("full_name must be a string")
        cleaned = value.strip()
        if len(cleaned) < 2 or len(cleaned) > 120:
            raise ValueError("full_name must be between 2 and 120 characters")
        return cleaned

    @validates("email")
    def validate_email(self, _key: str, value: str) -> str:
        """Normalize email to lowercase and verify basic email structure."""
        if not isinstance(value, str):
            raise ValueError("email must be a string")
        normalized = value.strip().lower()
        if len(normalized) > 255 or not EMAIL_REGEX.match(normalized):
            raise ValueError("email must be a valid email address up to 255 characters")
        return normalized

    @validates("phone_number")
    def validate_phone_number(self, _key: str, value: str | None) -> str | None:
        """Validate optional phone_number format when provided."""
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("phone_number must be a string")
        cleaned = value.strip()
        if not cleaned:
            return None
        if not PHONE_REGEX.match(cleaned):
            raise ValueError("phone_number must be 7-20 digits or standard phone characters")
        return cleaned

    @validates("hashed_password")
    def validate_hashed_password(self, _key: str, value: str) -> str:
        """Reject plain-text passwords and enforce Argon2 hash format."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("hashed_password cannot be empty")
        if not value.startswith(ARGON2_HASH_PREFIXES) or len(value.split("$")) < 5:
            raise ValueError(
                "Plain-text passwords cannot be stored; hashed_password must be a valid Argon2 hash"
            )
        return value

    @validates("role")
    def validate_role(self, _key: str, value: UserRole | str) -> UserRole:
        """Coerce and verify role belongs to UserRole."""
        if isinstance(value, UserRole):
            return value
        try:
            return UserRole(str(value))
        except ValueError as exc:
            raise ValueError(f"Invalid user role: {value}") from exc

    @validates("token_version")
    def validate_token_version(self, _key: str, value: int) -> int:
        """Ensure token_version is a positive integer (>= 1)."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("token_version must be an integer >= 1")
        return value

    @classmethod
    def ensure_public_registration_role(cls, role: UserRole | str) -> UserRole:
        """Prevent privilege escalation by rejecting ADMIN and OFFICER during public registration."""
        parsed = role if isinstance(role, UserRole) else UserRole(str(role))
        if parsed not in PUBLIC_REGISTRATION_ROLES:
            raise ValueError(
                "Public registration cannot assign ADMIN or OFFICER roles; "
                "allowed roles are CITIZEN and RESCUE_MEMBER"
            )
        return parsed
