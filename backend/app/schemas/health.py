from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Database connectivity diagnostics returned by health endpoints."""

    status: Literal["connected", "disconnected"]
    dialect: str = Field(..., examples=["postgresql"])
    target: str = Field(..., examples=["postgresql+pg8000://disaster_admin:***@localhost:5432/disaster_rescue"])
    latency_ms: float | None = Field(default=None, ge=0.0)
    error: str | None = None


class HealthResponse(BaseModel):
    """Structured service and database health payload."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp_utc: datetime
    database: DatabaseHealth


class RootResponse(BaseModel):
    """Root metadata payload for service discovery."""

    message: str
    version: str
    docs_url: str
    health_url: str
