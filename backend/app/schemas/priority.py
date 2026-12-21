from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.disaster_event import DisasterType, SeverityLevel
from app.models.priority_assessment import PriorityCategory
from app.models.sos_request import SOSStatus, SOSUrgency


class PriorityPredictRequest(BaseModel):
    """Input payload for stateless explainable emergency prioritization preview."""

    emergency_category: str = Field(..., min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    reported_urgency: SOSUrgency | None = None
    people_count: int = Field(default=1, ge=1, le=10000)
    medical_assistance_needed: bool = False
    trapped_indoors: bool = False
    life_threatening_conditions: list[str] = Field(default_factory=list, max_length=20)
    waiting_time_minutes: float = Field(default=0.0, ge=0.0, le=100800.0)

    # Optional hazard & geospatial context passed to the Phase 7 ML model when available
    disaster_type: DisasterType | None = None
    hazard_severity: SeverityLevel | None = None
    location_name: str | None = Field(default=None, max_length=150)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    severity_value: float | None = Field(default=None, ge=0.0)
    eq_depth_km: float | None = Field(default=None, ge=0.0, le=1000.0)
    source: str | None = Field(default=None, max_length=40)
    iso3: str | None = Field(default=None, max_length=3)
    affected_countries_count: int = Field(default=1, ge=1, le=200)

    @field_validator("emergency_category")
    @classmethod
    def strip_category(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("emergency_category must contain at least 2 non-whitespace characters")
        return cleaned

    @field_validator("life_threatening_conditions")
    @classmethod
    def clean_conditions(cls, values: list[str]) -> list[str]:
        return [v.strip() for v in values if isinstance(v, str) and v.strip()]


class AIPredictionBlock(BaseModel):
    """Transparent Phase 7 ML output; never fabricates predictions or claims calibration."""

    ai_available: bool
    model_name: str | None = None
    predicted_severity_level: str | None = None
    uncalibrated_class_scores: dict[str, float] | None = None
    score_calibration_notice: str
    used_fallback: bool
    fallback_reason: str | None = None


class PriorityFactorBreakdown(BaseModel):
    """Point contribution of each of the 7 explainable prioritization factors."""

    emergency_category: int
    predicted_severity: int
    people_affected: int
    medical_assistance: int
    life_threatening_conditions: int
    waiting_time: int
    location_and_hazard: int


class PriorityPredictResponse(BaseModel):
    """Complete explainable priority evaluation response."""

    priority_score: int = Field(..., ge=0, le=100)
    priority_category: PriorityCategory
    reasons: list[str]
    factor_breakdown: PriorityFactorBreakdown
    ai_prediction: AIPredictionBlock
    recommended_action: str
    requires_officer_verification: bool = True


class PriorityOverrideRequest(BaseModel):
    """Mandatory-reason officer override for an SOS request priority."""

    priority_category: PriorityCategory
    priority_score: int | None = Field(default=None, ge=0, le=100)
    reason: str = Field(..., min_length=5, max_length=1500)

    @field_validator("reason")
    @classmethod
    def validate_reason_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Mandatory override reason must be at least 5 non-whitespace characters")
        return cleaned


class PriorityAssessmentRecordRead(BaseModel):
    """Serialized persisted priority assessment or officer override audit row."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sos_request_id: uuid.UUID
    priority_score: int
    priority_category: PriorityCategory
    ai_predicted_level: str | None = None
    ai_model_name: str | None = None
    ai_model_scores: dict[str, float] | None = None
    ai_used_fallback: bool
    fallback_reason: str | None = None
    reasons: list[str]
    factor_breakdown: dict[str, int]
    recommended_action: str
    is_override: bool
    overridden_by_id: uuid.UUID | None = None
    override_reason: str | None = None
    created_at: datetime


class PrioritizedSOSItemResponse(BaseModel):
    """SOS request enriched with explainable priority metadata for command queues."""

    sos_id: uuid.UUID
    request_code: str
    emergency_type: str
    description: str
    status: SOSStatus
    reported_urgency: SOSUrgency
    people_count: int
    medical_assistance_needed: bool
    trapped_indoors: bool
    location_name: str | None = None
    city: str | None = None
    disaster_type: str | None = None
    waiting_time_minutes: float
    created_at: datetime

    priority_score: int
    priority_category: PriorityCategory
    reasons: list[str]
    factor_breakdown: PriorityFactorBreakdown
    ai_prediction: AIPredictionBlock
    recommended_action: str
    is_override: bool
    override_reason: str | None = None
    overridden_by_id: uuid.UUID | None = None
    requires_officer_verification: bool = True


class PrioritizedSOSDetailResponse(PrioritizedSOSItemResponse):
    """Single SOS priority view enriched with chronological assessment & override history."""

    assessment_history: list[PriorityAssessmentRecordRead] = []


class BenchmarkScenarioOrderItem(BaseModel):
    scenario_id: str
    label: str
    true_urgency_tier: str
    priority_category: str
    priority_score: int
    people_count: int
    medical_assistance_needed: bool
    waiting_time_minutes: float
    fifo_rank: int
    proposed_rank: int
    rank_delta: int


class SchedulingStrategyMetrics(BaseModel):
    strategy: str
    avg_critical_rank: float
    avg_high_rank: float
    critical_in_top_2: int
    critical_in_top_3: int
    medical_in_top_3: int
    people_served_in_top_3: int


class SchedulingBenchmarkResponse(BaseModel):
    scenario_count: int
    fifo_metrics: SchedulingStrategyMetrics
    proposed_metrics: SchedulingStrategyMetrics
    scenarios: list[BenchmarkScenarioOrderItem]
    methodology_note: str
