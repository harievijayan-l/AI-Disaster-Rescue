"""GIS disaster map endpoint returning privacy-safe, coordinate-validated markers."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.database.connection import get_db
from app.models import PriorityCategory, User
from app.services.map_service import GisMapDataResponse, build_gis_map_data

router = APIRouter()


@router.get(
    "/data",
    response_model=GisMapDataResponse,
    summary="Retrieve role-scoped GIS markers for disasters, SOS requests, and rescue teams",
)
def get_map_data(
    priority: PriorityCategory | None = Query(default=None),
    category: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status", max_length=60),
    q: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GisMapDataResponse:
    return build_gis_map_data(
        db,
        current_user=current_user,
        priority_filter=priority,
        category_filter=category,
        status_filter=status_filter,
        search=q,
    )
