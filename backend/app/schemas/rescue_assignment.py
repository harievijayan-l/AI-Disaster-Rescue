from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.notification import NotificationChannel, NotificationType
from app.models.rescue_assignment import AssignmentStatus
from app.schemas.disaster_event import StatusHistoryRead
from app.schemas.rescue_team import RescueTeamRead
from app.schemas.sos_request import SOSRequestRead


class RescueAssignmentCreate(BaseModel):
    """Officer/Admin dispatch payload assigning a rescue team to an SOS request."""

    sos_request_id: uuid.UUID
    rescue_team_id: uuid.UUID
    disaster_event_id: uuid.UUID | None = None
    priority_rank: int = Field(default=1, ge=1, le=100)
    instructions: str | None = Field(default=None, max_length=2000)


class RescueAssignmentProgressUpdate(BaseModel):
    """Field progress update submitted by the assigned rescue team leader or officer."""

    status: AssignmentStatus
    people_rescued: int | None = Field(default=None, ge=0, le=10000)
    notes: str | None = Field(default=None, max_length=2000)


class RescueAssignmentCompleteRequest(BaseModel):
    """Completion report submitted upon finishing or aborting a rescue mission."""

    status: AssignmentStatus = AssignmentStatus.COMPLETED
    people_rescued: int = Field(default=0, ge=0, le=10000)
    completion_notes: str = Field(..., min_length=3, max_length=3000)


class RescueAssignmentCancelRequest(BaseModel):
    """Cancellation payload requiring a mandatory operational reason."""

    reason: str = Field(..., min_length=5, max_length=1500)


class RescueAssignmentRead(BaseModel):
    """Serialized rescue dispatch assignment."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assignment_code: str
    sos_request_id: uuid.UUID
    rescue_team_id: uuid.UUID
    disaster_event_id: uuid.UUID | None = None
    assigned_by_id: uuid.UUID | None = None
    accepted_by_id: uuid.UUID | None = None
    cancelled_by_id: uuid.UUID | None = None
    status: AssignmentStatus
    priority_rank: int
    instructions: str | None = None
    completion_notes: str | None = None
    cancellation_reason: str | None = None
    people_rescued: int
    dispatched_at: datetime
    accepted_at: datetime | None = None
    arrived_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    sos_request: SOSRequestRead | None = None
    rescue_team: RescueTeamRead | None = None


class RescueAssignmentDetailResponse(RescueAssignmentRead):
    """Detailed mission assignment view with status audit trail."""

    status_history: list[StatusHistoryRead] = []


class NotificationRead(BaseModel):
    """Serialized user notification entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    disaster_event_id: uuid.UUID | None = None
    sos_request_id: uuid.UUID | None = None
    rescue_assignment_id: uuid.UUID | None = None
    notification_type: NotificationType
    channel: NotificationChannel
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class NotificationMarkAllResponse(BaseModel):
    """Summary count of notifications marked read."""

    updated_count: int
