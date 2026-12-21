from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LocationBase(BaseModel):
    """Shared validated location attributes."""

    name: str = Field(..., min_length=2, max_length=150)
    address_line: str | None = Field(default=None, max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    state_province: str = Field(..., min_length=2, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    country_code: str = Field(default="US", min_length=2, max_length=2)
    latitude: Decimal = Field(..., ge=Decimal("-90.0"), le=Decimal("90.0"))
    longitude: Decimal = Field(..., ge=Decimal("-180.0"), le=Decimal("180.0"))
    zone_code: str | None = Field(default=None, max_length=40)
    elevation_meters: int | None = None

    @field_validator("name", "city", "state_province")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Location text fields must contain at least 2 non-whitespace characters")
        return cleaned

    @field_validator("country_code")
    @classmethod
    def normalize_country_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 2 or not cleaned.isalpha():
            raise ValueError("country_code must be a 2-letter ISO code")
        return cleaned


class LocationCreate(LocationBase):
    """Payload to create a normalized location record."""


class LocationRead(LocationBase):
    """Serialized location record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
