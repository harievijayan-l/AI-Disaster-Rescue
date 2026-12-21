from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import PUBLIC_REGISTRATION_ROLES, UserRole


class UserPublicRegister(BaseModel):
    """Validated payload for public registration; blocks ADMIN and OFFICER assignment."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole = Field(default=UserRole.CITIZEN)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("full_name must contain at least 2 non-whitespace characters")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("password cannot be blank or whitespace only")
        return value

    @field_validator("role")
    @classmethod
    def disallow_privileged_public_roles(cls, value: UserRole) -> UserRole:
        if value not in PUBLIC_REGISTRATION_ROLES:
            raise ValueError(
                "Self-assignment of ADMIN or OFFICER roles is forbidden during public registration"
            )
        return value


class UserRead(BaseModel):
    """Safe user projection schema; never exposes hashed_password."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone_number: str | None = None
    role: UserRole
    is_active: bool
    is_verified: bool
    token_version: int
    created_at: datetime
    updated_at: datetime | None = None


class LoginRequest(BaseModel):
    """Validated user login payload."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class AuthSessionResponse(BaseModel):
    """Authenticated browser session response (JWT stored in HttpOnly cookie, never in JSON body)."""

    user: UserRead
    permissions: list[str]
    redirect_to: str
    csrf_token: str | None = None


class LogoutResponse(BaseModel):
    """Logout confirmation payload."""

    detail: str


class UserRoleUpdateRequest(BaseModel):
    """Admin-only role assignment request."""

    role: UserRole


class UserStatusUpdateRequest(BaseModel):
    """Admin-only account activation/deactivation request."""

    is_active: bool


class AdminDashboardResponse(BaseModel):
    """Live database-backed summary for ADMIN dashboard."""

    user: UserRead
    permissions: list[str]
    total_users: int
    active_users: int
    role_counts: dict[str, int]


class OfficerDashboardResponse(BaseModel):
    """Live database-backed summary for OFFICER dashboard."""

    user: UserRead
    permissions: list[str]
    active_rescue_members: int
    active_citizens: int
    disaster_reports_count: int
    rescue_operations_count: int


class RescueDashboardResponse(BaseModel):
    """Live database-backed summary for RESCUE_MEMBER dashboard."""

    user: UserRead
    permissions: list[str]
    assigned_missions_count: int
    completed_reports_count: int


class CitizenDashboardResponse(BaseModel):
    """Live database-backed summary for CITIZEN dashboard."""

    user: UserRead
    permissions: list[str]
    own_reports_count: int
    own_requests_count: int
