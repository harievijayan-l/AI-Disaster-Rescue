"""Real-database analytics dashboard and sanitized CSV export endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database.connection import get_db
from app.models import PriorityCategory, SOSStatus, User, UserRole
from app.services.analytics_service import build_analytics_summary, export_analytics_csv

router = APIRouter()


@router.get(
    "/summary",
    summary="Compute real-database analytics KPIs and chart datasets (OFFICER/ADMIN only)",
)
def get_analytics_summary(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    category: str | None = Query(default=None, max_length=120),
    priority: PriorityCategory | None = Query(default=None),
    status_filter: SOSStatus | None = Query(default=None, alias="status"),
    _current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICER)),
    db: Session = Depends(get_db),
) -> dict:
    return build_analytics_summary(
        db,
        start_date=start_date,
        end_date=end_date,
        category=category,
        priority=priority,
        status_filter=status_filter,
    )


@router.get(
    "/export.csv",
    summary="Export privacy-safe SOS analytics records as CSV (OFFICER/ADMIN only)",
)
def download_analytics_csv(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    category: str | None = Query(default=None, max_length=120),
    priority: PriorityCategory | None = Query(default=None),
    status_filter: SOSStatus | None = Query(default=None, alias="status"),
    _current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICER)),
    db: Session = Depends(get_db),
) -> Response:
    csv_text = export_analytics_csv(
        db,
        start_date=start_date,
        end_date=end_date,
        category=category,
        priority=priority,
        status_filter=status_filter,
    )
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="disaster_analytics_export.csv"'},
    )
