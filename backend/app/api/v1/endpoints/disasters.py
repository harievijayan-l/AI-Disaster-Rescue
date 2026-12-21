import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import (
    Permission,
    get_current_user,
    require_permission,
    require_role,
)
from app.database.connection import get_db
from app.models import DisasterStatus, DisasterType, SeverityLevel, User, UserRole
from app.schemas.disaster_event import (
    DisasterEventCreate,
    DisasterEventDetailResponse,
    DisasterEventRead,
    DisasterEventStatusUpdate,
    DisasterEventVerifyRequest,
)
from app.services import disaster_service

router = APIRouter()


@router.get(
    "",
    response_model=list[DisasterEventRead],
    summary="List disaster reports scoped by role visibility and search filters",
)
def list_disasters(
    status_filter: DisasterStatus | None = Query(default=None, alias="status"),
    severity: SeverityLevel | None = Query(default=None),
    disaster_type: DisasterType | None = Query(default=None),
    city: str | None = Query(default=None, max_length=100),
    q: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DisasterEventRead]:
    events = disaster_service.list_disaster_events(
        db,
        current_user=current_user,
        status_filter=status_filter,
        severity_filter=severity,
        disaster_type_filter=disaster_type,
        city=city,
        search=q,
    )
    return [DisasterEventRead.model_validate(item) for item in events]


@router.post(
    "",
    response_model=DisasterEventDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a disaster event report (always unverified on creation)",
)
def report_disaster(
    payload: DisasterEventCreate,
    current_user: User = Depends(
        require_permission(
            Permission.DISASTER_REPORTS_CREATE,
            Permission.DISASTER_REPORTS_VIEW_ALL,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> DisasterEventDetailResponse:
    event = disaster_service.create_disaster_event(
        db,
        current_user=current_user,
        payload=payload,
    )
    return DisasterEventDetailResponse.model_validate(event)


@router.get(
    "/{event_id}",
    response_model=DisasterEventDetailResponse,
    summary="Retrieve disaster event details and status history",
)
def get_disaster(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisasterEventDetailResponse:
    event = disaster_service.get_disaster_event(
        db,
        event_id=event_id,
        current_user=current_user,
    )
    return DisasterEventDetailResponse.model_validate(event)


@router.post(
    "/{event_id}/verify",
    response_model=DisasterEventDetailResponse,
    summary="Verify or mark false-alarm on a disaster report (OFFICER/ADMIN only)",
)
def verify_disaster(
    event_id: uuid.UUID,
    payload: DisasterEventVerifyRequest,
    officer_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.DISASTER_REPORTS_VERIFY)),
    db: Session = Depends(get_db),
) -> DisasterEventDetailResponse:
    event = disaster_service.verify_disaster_event(
        db,
        event_id=event_id,
        officer_user=officer_user,
        payload=payload,
    )
    return DisasterEventDetailResponse.model_validate(event)


@router.patch(
    "/{event_id}/status",
    response_model=DisasterEventDetailResponse,
    summary="Transition disaster operational status (OFFICER/ADMIN only)",
)
def update_disaster_status(
    event_id: uuid.UUID,
    payload: DisasterEventStatusUpdate,
    officer_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.DISASTER_REPORTS_VERIFY)),
    db: Session = Depends(get_db),
) -> DisasterEventDetailResponse:
    event = disaster_service.update_disaster_status(
        db,
        event_id=event_id,
        officer_user=officer_user,
        payload=payload,
    )
    return DisasterEventDetailResponse.model_validate(event)
