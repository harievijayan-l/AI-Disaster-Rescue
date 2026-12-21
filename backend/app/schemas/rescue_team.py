from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.rescue_team import TeamSpecialization, TeamStatus
from app.schemas.disaster_event import StatusHistoryRead
from app.schemas.location import LocationRead


def _clean_string_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in values:
        item = str(raw).strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            cleaned.append(item)
    return cleaned


class RescueTeamCreate(BaseModel):
    """Payload to register a field rescue team unit."""

    team_code: str = Field(..., min_length=3, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    specialization: TeamSpecialization
    status: TeamStatus = TeamStatus.AVAILABLE
    leader_id: uuid.UUID | None = None
    base_location_id: uuid.UUID | None = None
    capacity: int = Field(default=6, ge=1, le=500)
    active_members_count: int = Field(default=1, ge=0, le=500)
    vehicle_type: str | None = Field(default=None, max_length=80)
    contact_radio_channel: str | None = Field(default=None, max_length=40)
    contact_phone: str | None = Field(default=None, max_length=25)
    skills: list[str] = Field(default_factory=list, max_length=30)
    equipment: list[str] = Field(default_factory=list, max_length=40)
    current_latitude: Decimal | None = Field(default=None, ge=Decimal("-90.0"), le=Decimal("90.0"))
    current_longitude: Decimal | None = Field(default=None, ge=Decimal("-180.0"), le=Decimal("180.0"))

    @field_validator("team_code", "name")
    @classmethod
    def strip_labels(cls, value: str) -> str:
        return value.strip()

    @field_validator("skills", "equipment")
    @classmethod
    def normalize_tags(cls, values: list[str]) -> list[str]:
        return _clean_string_list(values)

    @model_validator(mode="after")
    def validate_constraints(self):
        if self.active_members_count > self.capacity:
            raise ValueError("active_members_count cannot exceed team capacity")
        if (self.current_latitude is None) != (self.current_longitude is None):
            raise ValueError("Provide both current_latitude and current_longitude together")
        return self


class RescueTeamUpdate(BaseModel):
    """Partial update payload for rescue team status, leader, base location, or roster size."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    specialization: TeamSpecialization | None = None
    status: TeamStatus | None = None
    leader_id: uuid.UUID | None = None
    base_location_id: uuid.UUID | None = None
    capacity: int | None = Field(default=None, ge=1, le=500)
    active_members_count: int | None = Field(default=None, ge=0, le=500)
    vehicle_type: str | None = Field(default=None, max_length=80)
    contact_radio_channel: str | None = Field(default=None, max_length=40)
    contact_phone: str | None = Field(default=None, max_length=25)
    skills: list[str] | None = Field(default=None, max_length=30)
    equipment: list[str] | None = Field(default=None, max_length=40)
    is_active: bool | None = None
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("skills", "equipment")
    @classmethod
    def normalize_optional_tags(cls, values: list[str] | None) -> list[str] | None:
        return None if values is None else _clean_string_list(values)


class TeamLocationUpdateRequest(BaseModel):
    """Validated live GPS coordinate update for a rescue team."""

    latitude: Decimal = Field(..., ge=Decimal("-90.0"), le=Decimal("90.0"))
    longitude: Decimal = Field(..., ge=Decimal("-180.0"), le=Decimal("180.0"))


class TeamAvailabilityUpdateRequest(BaseModel):
    """Validated operational availability change for a rescue team."""

    status: TeamStatus
    reason: str | None = Field(default=None, max_length=500)


class TeamLeaderOption(BaseModel):
    """Active RESCUE_MEMBER user option for team leader assignment dropdowns."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str


class RescueTeamRead(BaseModel):
    """Serialized rescue team representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    team_code: str
    name: str
    specialization: TeamSpecialization
    status: TeamStatus
    leader_id: uuid.UUID | None = None
    base_location_id: uuid.UUID | None = None
    capacity: int
    active_members_count: int
    vehicle_type: str | None = None
    contact_radio_channel: str | None = None
    contact_phone: str | None = None
    skills: list[str] = Field(default_factory=list)
    equipment: list[str] = Field(default_factory=list)
    current_latitude: Decimal | None = None
    current_longitude: Decimal | None = None
    location_updated_at: datetime | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    base_location: LocationRead | None = None


class TeamRecommendationItem(BaseModel):
    """Advisory ranked rescue team recommendation for officer approval."""

    team_id: uuid.UUID
    team_code: str
    name: str
    specialization: TeamSpecialization
    status: TeamStatus
    is_active: bool
    capacity: int
    active_members_count: int
    active_assignments_count: int
    distance_km: float | None = None
    suitability_score: int = Field(..., ge=0, le=100)
    is_eligible: bool
    already_assigned: bool = False
    reasons: list[str]


class TeamRecommendationResponse(BaseModel):
    """Explainable ranked rescue team suggestions for one SOS request (never auto-assigns)."""

    sos_id: uuid.UUID
    request_code: str
    emergency_type: str
    priority_category: str
    priority_score: int
    requires_officer_approval: bool = True
    recommendations: list[TeamRecommendationItem]


class TeamAssignmentSummary(BaseModel):
    """Lightweight assignment history row attached to a rescue team profile."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assignment_code: str
    sos_request_id: uuid.UUID
    status: str
    priority_rank: int
    people_rescued: int
    dispatched_at: datetime
    accepted_at: datetime | None = None
    arrived_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None


class TeamHistoryResponse(BaseModel):
    """Assignment and status audit history for a rescue team."""

    team_id: uuid.UUID
    team_code: str
    assignments: list[TeamAssignmentSummary]
    status_history: list[StatusHistoryRead]
