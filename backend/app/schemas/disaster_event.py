from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.disaster_event import DisasterStatus, DisasterType, SeverityLevel
from app.models.status_history import TrackedEntityType
from app.schemas.location import LocationCreate, LocationRead


class StatusHistoryRead(BaseModel):
    """Audit trail entry for status transitions."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entity_type: TrackedEntityType
    disaster_event_id: uuid.UUID | None = None
    sos_request_id: uuid.UUID | None = None
    rescue_team_id: uuid.UUID | None = None
    rescue_assignment_id: uuid.UUID | None = None
    changed_by_id: uuid.UUID | None = None
    previous_status: str | None = None
    new_status: str
    change_reason: str | None = None
    created_at: datetime


class DisasterEventCreate(BaseModel):
    """Payload to report a disaster event using an existing or inline location."""

    title: str = Field(..., min_length=3, max_length=180)
    description: str = Field(..., min_length=5, max_length=4000)
    disaster_type: DisasterType
    severity: SeverityLevel = SeverityLevel.MEDIUM
    location_id: uuid.UUID | None = None
    location: LocationCreate | None = None
    affected_population_estimate: int = Field(default=0, ge=0, le=50_000_000)
    impact_radius_km: Decimal | None = Field(default=None, gt=Decimal("0"))
    occurred_at: datetime | None = None

    @field_validator("title", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_location_source(self):
        if (self.location_id is None and self.location is None) or (
            self.location_id is not None and self.location is not None
        ):
            raise ValueError("Provide exactly one of location_id or inline location")
        return self


class DisasterEventVerifyRequest(BaseModel):
    """Officer/Admin verification or false-alarm disposition payload."""

    is_verified: bool = True
    severity: SeverityLevel | None = None
    status: DisasterStatus | None = None
    affected_population_estimate: int | None = Field(default=None, ge=0, le=50_000_000)
    notes: str | None = Field(default=None, max_length=1000)


class DisasterEventStatusUpdate(BaseModel):
    """Officer/Admin operational lifecycle update for a disaster event."""

    status: DisasterStatus
    severity: SeverityLevel | None = None
    reason: str | None = Field(default=None, max_length=1000)


class DisasterEventRead(BaseModel):
    """Serialized disaster event response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    title: str
    description: str
    disaster_type: DisasterType
    severity: SeverityLevel
    status: DisasterStatus
    location_id: uuid.UUID
    reported_by_id: uuid.UUID | None = None
    verified_by_id: uuid.UUID | None = None
    affected_population_estimate: int
    impact_radius_km: Decimal | None = None
    is_verified: bool
    occurred_at: datetime
    verified_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    location: LocationRead | None = None


class DisasterEventDetailResponse(DisasterEventRead):
    """Disaster event response enriched with its ordered status audit trail."""

    status_history: list[StatusHistoryRead] = []
