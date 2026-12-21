import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import Permission, require_permission, require_role
from app.database.connection import get_db
from app.models import AssignmentStatus, User, UserRole
from app.schemas.disaster_event import StatusHistoryRead
from app.schemas.rescue_assignment import (
    RescueAssignmentCancelRequest,
    RescueAssignmentCompleteRequest,
    RescueAssignmentCreate,
    RescueAssignmentDetailResponse,
    RescueAssignmentProgressUpdate,
    RescueAssignmentRead,
)
from app.schemas.rescue_team import TeamRecommendationResponse
from app.services import recommendation_service, rescue_service

router = APIRouter()


@router.get(
    "",
    response_model=list[RescueAssignmentRead],
    summary="List rescue missions (all for OFFICER/ADMIN; own team missions for RESCUE_MEMBER)",
)
def list_assignments(
    status_filter: AssignmentStatus | None = Query(default=None, alias="status"),
    team_id: uuid.UUID | None = Query(default=None),
    sos_request_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_VIEW_ASSIGNED,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> list[RescueAssignmentRead]:
    items = rescue_service.list_rescue_assignments(
        db,
        current_user=current_user,
        status_filter=status_filter,
        team_id=team_id,
        sos_request_id=sos_request_id,
    )
    return [RescueAssignmentRead.model_validate(item) for item in items]


@router.post(
    "",
    response_model=RescueAssignmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Dispatch a rescue team to an SOS request (OFFICER/ADMIN only)",
)
def dispatch_rescue_team(
    payload: RescueAssignmentCreate,
    dispatcher: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.RESCUE_TEAMS_ASSIGN)),
    db: Session = Depends(get_db),
) -> RescueAssignmentDetailResponse:
    assignment = rescue_service.create_rescue_assignment(
        db,
        dispatcher=dispatcher,
        payload=payload,
    )
    return RescueAssignmentDetailResponse.model_validate(assignment)


@router.get(
    "/recommendations/{sos_id}",
    response_model=TeamRecommendationResponse,
    summary="Advisory ranked rescue team recommendations for an SOS request (OFFICER/ADMIN only)",
)
def get_team_recommendations(
    sos_id: uuid.UUID,
    officer_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.RESCUE_TEAMS_ASSIGN)),
    db: Session = Depends(get_db),
) -> TeamRecommendationResponse:
    return recommendation_service.recommend_teams_for_sos(
        db,
        sos_id=sos_id,
        officer_user=officer_user,
    )


@router.get(
    "/{assignment_id}",
    response_model=RescueAssignmentDetailResponse,
    summary="Retrieve mission details (assigned team leader or OFFICER/ADMIN)",
)
def get_assignment(
    assignment_id: uuid.UUID,
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_VIEW_ASSIGNED,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueAssignmentDetailResponse:
    assignment = rescue_service.get_rescue_assignment(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
    )
    return RescueAssignmentDetailResponse.model_validate(assignment)


@router.get(
    "/{assignment_id}/history",
    response_model=list[StatusHistoryRead],
    summary="Retrieve ordered audit trail for a rescue assignment",
)
def get_assignment_history(
    assignment_id: uuid.UUID,
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_VIEW_ASSIGNED,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> list[StatusHistoryRead]:
    history = rescue_service.get_assignment_history(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
    )
    return [StatusHistoryRead.model_validate(entry) for entry in history]


@router.post(
    "/{assignment_id}/accept",
    response_model=RescueAssignmentDetailResponse,
    summary="Confirm acceptance of a rescue mission (assigned RESCUE_MEMBER or OFFICER/ADMIN)",
)
def accept_assignment(
    assignment_id: uuid.UUID,
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_UPDATE_PROGRESS,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueAssignmentDetailResponse:
    assignment = rescue_service.accept_rescue_assignment(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
    )
    return RescueAssignmentDetailResponse.model_validate(assignment)


@router.post(
    "/{assignment_id}/cancel",
    response_model=RescueAssignmentDetailResponse,
    summary="Cancel a rescue mission with mandatory reason (assigned RESCUE_MEMBER or OFFICER/ADMIN)",
)
def cancel_assignment(
    assignment_id: uuid.UUID,
    payload: RescueAssignmentCancelRequest,
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_UPDATE_PROGRESS,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueAssignmentDetailResponse:
    assignment = rescue_service.cancel_rescue_assignment(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        payload=payload,
    )
    return RescueAssignmentDetailResponse.model_validate(assignment)


@router.patch(
    "/{assignment_id}/progress",
    response_model=RescueAssignmentDetailResponse,
    summary="Update mission execution progress (assigned RESCUE_MEMBER or OFFICER/ADMIN)",
)
def update_mission_progress(
    assignment_id: uuid.UUID,
    payload: RescueAssignmentProgressUpdate,
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_UPDATE_PROGRESS,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueAssignmentDetailResponse:
    assignment = rescue_service.update_assignment_progress(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        payload=payload,
    )
    return RescueAssignmentDetailResponse.model_validate(assignment)


@router.post(
    "/{assignment_id}/complete",
    response_model=RescueAssignmentDetailResponse,
    summary="Submit rescue mission completion report (assigned RESCUE_MEMBER or OFFICER/ADMIN)",
)
def submit_mission_completion(
    assignment_id: uuid.UUID,
    payload: RescueAssignmentCompleteRequest,
    current_user: User = Depends(
        require_permission(
            Permission.MISSIONS_SUBMIT_COMPLETION,
            Permission.RESCUE_OPS_MANAGE,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueAssignmentDetailResponse:
    assignment = rescue_service.complete_rescue_assignment(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        payload=payload,
    )
    return RescueAssignmentDetailResponse.model_validate(assignment)
