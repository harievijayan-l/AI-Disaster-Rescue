import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import (
    Permission,
    get_current_user,
    require_permission,
    require_role,
)
from app.database.connection import get_db
from app.models import PriorityCategory, SOSStatus, User, UserRole
from app.schemas.priority import (
    PrioritizedSOSDetailResponse,
    PrioritizedSOSItemResponse,
    PriorityOverrideRequest,
    PriorityPredictRequest,
    PriorityPredictResponse,
    SchedulingBenchmarkResponse,
)
from app.services import priority_benchmark, priority_engine, priority_service

router = APIRouter()


@router.post(
    "/predict",
    response_model=PriorityPredictResponse,
    summary="Compute explainable emergency priority preview using Phase 7 ML + safety fallback rules",
)
def predict_priority(
    payload: PriorityPredictRequest,
    _current_user: User = Depends(get_current_user),
) -> PriorityPredictResponse:
    return priority_engine.evaluate_emergency_priority(payload)


@router.get(
    "/requests",
    response_model=list[PrioritizedSOSItemResponse],
    summary="List SOS requests sorted Critical -> High -> Medium -> Low (OFFICER/ADMIN only)",
)
def list_prioritized_requests(
    category: PriorityCategory | None = Query(default=None),
    status_filter: SOSStatus | None = Query(default=None, alias="status"),
    used_fallback: bool | None = Query(default=None),
    is_override: bool | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    _officer: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.DISASTER_REPORTS_VIEW_ALL)),
    db: Session = Depends(get_db),
) -> list[PrioritizedSOSItemResponse]:
    return priority_service.list_prioritized_sos_requests(
        db,
        category=category,
        status_filter=status_filter,
        used_fallback=used_fallback,
        is_override=is_override,
        search=q,
    )


@router.get(
    "/benchmark",
    response_model=SchedulingBenchmarkResponse,
    summary="Compare FIFO arrival scheduling against AI-assisted explainable prioritization",
)
def get_priority_benchmark(
    _officer: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.DISASTER_REPORTS_VIEW_ALL)),
) -> SchedulingBenchmarkResponse:
    return priority_benchmark.run_fifo_comparison_benchmark()


@router.get(
    "/{sos_id}",
    response_model=PrioritizedSOSDetailResponse,
    summary="Retrieve explainable priority details and override history for one SOS request",
)
def get_priority_detail(
    sos_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PrioritizedSOSDetailResponse:
    return priority_service.get_sos_priority_detail(
        db,
        sos_id=sos_id,
        current_user=current_user,
    )


@router.patch(
    "/{sos_id}/override",
    response_model=PrioritizedSOSDetailResponse,
    summary="Override an SOS priority with mandatory reason logging (OFFICER/ADMIN only)",
)
def override_priority(
    sos_id: uuid.UUID,
    payload: PriorityOverrideRequest,
    officer_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.RESCUE_OPS_MANAGE)),
    db: Session = Depends(get_db),
) -> PrioritizedSOSDetailResponse:
    return priority_service.override_sos_priority(
        db,
        sos_id=sos_id,
        officer_user=officer_user,
        payload=payload,
    )
