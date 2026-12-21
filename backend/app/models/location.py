from decimal import Decimal
import re
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.database.connection import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.rescue_team import RescueTeam
    from app.models.sos_request import SOSRequest

COUNTRY_CODE_REGEX = re.compile(r"^[A-Za-z]{2}$")


class Location(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized geographic and administrative location shared across operations."""

    __tablename__ = "locations"
    __table_args__ = (
        CheckConstraint("length(trim(name)) >= 2", name="name_min_length"),
        CheckConstraint("length(trim(city)) >= 2", name="city_min_length"),
        CheckConstraint("length(trim(state_province)) >= 2", name="state_min_length"),
        CheckConstraint(
            "length(country_code) = 2 AND country_code = upper(country_code)",
            name="country_code_iso2",
        ),
        CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name="latitude_range",
        ),
        CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name="longitude_range",
        ),
        Index("ix_locations_city_state", "city", "state_province"),
        Index("ix_locations_zone_code", "zone_code"),
        Index("ix_locations_lat_lon", "latitude", "longitude"),
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    address_line: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state_province: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    country_code: Mapped[str] = mapped_column(
        String(2),
        nullable=False,
        default="US",
        server_default="US",
    )
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    zone_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    elevation_meters: Mapped[int | None] = mapped_column(Integer, nullable=True)

    disaster_events: Mapped[list["DisasterEvent"]] = relationship(
        "DisasterEvent",
        back_populates="location",
    )
    sos_requests: Mapped[list["SOSRequest"]] = relationship(
        "SOSRequest",
        back_populates="location",
    )
    rescue_teams: Mapped[list["RescueTeam"]] = relationship(
        "RescueTeam",
        back_populates="base_location",
    )

    @validates("name", "city", "state_province")
    def validate_required_text(self, key: str, value: str) -> str:
        """Trim and validate required non-blank location labels."""
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError(f"{key} must be at least 2 characters")
        return cleaned

    @validates("country_code")
    def validate_country_code(self, _key: str, value: str) -> str:
        """Enforce uppercase 2-letter ISO country code."""
        if not isinstance(value, str) or not COUNTRY_CODE_REGEX.match(value.strip()):
            raise ValueError("country_code must be a 2-letter ISO 3166-1 alpha-2 code")
        return value.strip().upper()

    @validates("latitude")
    def validate_latitude(self, _key: str, value: Decimal | float | int) -> Decimal:
        """Ensure latitude is within valid WGS84 range [-90, 90]."""
        coord = Decimal(str(value))
        if coord < Decimal("-90.0") or coord > Decimal("90.0"):
            raise ValueError("latitude must be between -90.0 and 90.0")
        return coord

    @validates("longitude")
    def validate_longitude(self, _key: str, value: Decimal | float | int) -> Decimal:
        """Ensure longitude is within valid WGS84 range [-180, 180]."""
        coord = Decimal(str(value))
        if coord < Decimal("-180.0") or coord > Decimal("180.0"):
            raise ValueError("longitude must be between -180.0 and 180.0")
        return coord
