import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import Permission, get_current_user, require_permission
from app.database.connection import get_db
from app.models import SOSStatus, SOSUrgency, User
from app.schemas.sos_request import (
    SOSRequestCreate,
    SOSRequestDetailResponse,
    SOSRequestRead,
    SOSRequestUpdateStatus,
)
from app.services import sos_service

router = APIRouter()


@router.get(
    "",
    response_model=list[SOSRequestRead],
    summary="List SOS requests scoped by ownership, mission assignment, or command oversight",
)
def list_sos_requests(
    status_filter: SOSStatus | None = Query(default=None, alias="status"),
    urgency: SOSUrgency | None = Query(default=None),
    disaster_event_id: uuid.UUID | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(
        require_permission(
            Permission.REQUESTS_TRACK_OWN,
            Permission.DISASTER_REPORTS_VIEW_ALL,
            Permission.MISSIONS_VIEW_ASSIGNED,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> list[SOSRequestRead]:
    items = sos_service.list_sos_requests(
        db,
        current_user=current_user,
        status_filter=status_filter,
        urgency_filter=urgency,
        disaster_event_id=disaster_event_id,
        search=q,
    )
    return [SOSRequestRead.model_validate(item) for item in items]


@router.post(
    "",
    response_model=SOSRequestDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an emergency SOS distress request",
)
def create_sos(
    payload: SOSRequestCreate,
    current_user: User = Depends(
        require_permission(
            Permission.DISASTER_REPORTS_CREATE,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> SOSRequestDetailResponse:
    sos = sos_service.create_sos_request(
        db,
        current_user=current_user,
        payload=payload,
    )
    return SOSRequestDetailResponse.model_validate(sos)


@router.get(
    "/{sos_id}",
    response_model=SOSRequestDetailResponse,
    summary="Retrieve an SOS request with audit history (owner, assigned team, or OFFICER/ADMIN)",
)
def get_sos(
    sos_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SOSRequestDetailResponse:
    sos = sos_service.get_sos_request(db, sos_id=sos_id, current_user=current_user)
    return SOSRequestDetailResponse.model_validate(sos)


@router.patch(
    "/{sos_id}/status",
    response_model=SOSRequestDetailResponse,
    summary="Triage/update SOS status (OFFICER/ADMIN) or cancel own pending SOS (CITIZEN)",
)
def update_sos_status(
    sos_id: uuid.UUID,
    payload: SOSRequestUpdateStatus,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SOSRequestDetailResponse:
    sos = sos_service.update_sos_status(
        db,
        sos_id=sos_id,
        current_user=current_user,
        payload=payload,
    )
    return SOSRequestDetailResponse.model_validate(sos)
