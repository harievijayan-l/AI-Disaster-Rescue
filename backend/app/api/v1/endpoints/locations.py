import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import Permission, get_current_user, require_permission
from app.database.connection import get_db
from app.models import Location, User
from app.schemas.location import LocationCreate, LocationRead

router = APIRouter()


@router.get(
    "",
    response_model=list[LocationRead],
    summary="List normalized operational locations",
)
def list_locations(
    city: str | None = Query(default=None, max_length=100),
    zone_code: str | None = Query(default=None, max_length=40),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LocationRead]:
    stmt = select(Location)
    if city and city.strip():
        stmt = stmt.where(Location.city.ilike(f"%{city.strip()}%"))
    if zone_code and zone_code.strip():
        stmt = stmt.where(Location.zone_code == zone_code.strip())
    locations = db.scalars(stmt.order_by(Location.created_at.desc())).all()
    return [LocationRead.model_validate(loc) for loc in locations]


@router.post(
    "",
    response_model=LocationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a normalized geographic location",
)
def create_location(
    payload: LocationCreate,
    _current_user: User = Depends(
        require_permission(
            Permission.DISASTER_REPORTS_CREATE,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> LocationRead:
    location = Location(**payload.model_dump())
    db.add(location)
    db.commit()
    db.refresh(location)
    return LocationRead.model_validate(location)


@router.get(
    "/{location_id}",
    response_model=LocationRead,
    summary="Retrieve a location by ID",
)
def get_location(
    location_id: uuid.UUID,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LocationRead:
    location = db.get(Location, location_id)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Location not found",
        )
    return LocationRead.model_validate(location)
