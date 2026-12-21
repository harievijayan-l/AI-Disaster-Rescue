from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.sos_request import SOSStatus, SOSUrgency
from app.schemas.disaster_event import StatusHistoryRead
from app.schemas.location import LocationCreate, LocationRead


class SOSRequestCreate(BaseModel):
    """Payload to submit an emergency SOS distress request."""

    disaster_event_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    location: LocationCreate | None = None
    emergency_type: str = Field(..., min_length=2, max_length=80)
    description: str = Field(..., min_length=5, max_length=4000)
    people_count: int = Field(default=1, ge=1, le=10000)
    urgency: SOSUrgency = SOSUrgency.HIGH
    contact_phone: str | None = Field(default=None, max_length=20)
    trapped_indoors: bool = False
    medical_assistance_needed: bool = False

    @field_validator("emergency_type", "description")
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


class SOSRequestUpdateStatus(BaseModel):
    """Payload to triage or update an SOS request lifecycle status."""

    status: SOSStatus
    urgency: SOSUrgency | None = None
    priority_score: int | None = Field(default=None, ge=0, le=100)
    disaster_event_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=1000)


class SOSRequestRead(BaseModel):
    """Serialized SOS distress request."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request_code: str
    requester_id: uuid.UUID
    disaster_event_id: uuid.UUID | None = None
    location_id: uuid.UUID
    emergency_type: str
    description: str
    people_count: int
    urgency: SOSUrgency
    status: SOSStatus
    priority_score: int
    contact_phone: str | None = None
    trapped_indoors: bool
    medical_assistance_needed: bool
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    location: LocationRead | None = None


class SOSRequestDetailResponse(SOSRequestRead):
    """Detailed SOS request view including status transition history."""

    status_history: list[StatusHistoryRead] = []
