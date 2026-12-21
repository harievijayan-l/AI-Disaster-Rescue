import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import Permission, require_permission, require_role
from app.database.connection import get_db
from app.models import TeamSpecialization, TeamStatus, User, UserRole
from app.schemas.rescue_team import (
    RescueTeamCreate,
    RescueTeamRead,
    RescueTeamUpdate,
    TeamAvailabilityUpdateRequest,
    TeamHistoryResponse,
    TeamLeaderOption,
    TeamLocationUpdateRequest,
)
from app.services import rescue_service

router = APIRouter()


@router.get(
    "",
    response_model=list[RescueTeamRead],
    summary="List rescue teams (OFFICER/ADMIN/RESCUE_MEMBER only)",
)
def list_teams(
    status_filter: TeamStatus | None = Query(default=None, alias="status"),
    specialization: TeamSpecialization | None = Query(default=None),
    mine_only: bool = Query(default=False),
    current_user: User = Depends(
        require_permission(
            Permission.RESCUE_OPS_MANAGE,
            Permission.MISSIONS_VIEW_ASSIGNED,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> list[RescueTeamRead]:
    teams = rescue_service.list_rescue_teams(
        db,
        current_user=current_user,
        status_filter=status_filter,
        specialization_filter=specialization,
        mine_only=mine_only,
    )
    return [RescueTeamRead.model_validate(team) for team in teams]


@router.post(
    "",
    response_model=RescueTeamRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a rescue team unit (OFFICER/ADMIN only)",
)
def create_team(
    payload: RescueTeamCreate,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.RESCUE_OPS_MANAGE)),
    db: Session = Depends(get_db),
) -> RescueTeamRead:
    team = rescue_service.create_rescue_team(
        db,
        current_user=current_user,
        payload=payload,
    )
    return RescueTeamRead.model_validate(team)


@router.get(
    "/leaders",
    response_model=list[TeamLeaderOption],
    summary="List active RESCUE_MEMBER accounts eligible as team leaders (OFFICER/ADMIN only)",
)
def list_leaders(
    _current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[TeamLeaderOption]:
    leaders = rescue_service.list_team_leaders(db)
    return [TeamLeaderOption.model_validate(leader) for leader in leaders]


@router.get(
    "/{team_id}",
    response_model=RescueTeamRead,
    summary="Get a rescue team by ID (OFFICER/ADMIN/RESCUE_MEMBER only)",
)
def get_team(
    team_id: uuid.UUID,
    _current_user: User = Depends(
        require_permission(
            Permission.RESCUE_OPS_MANAGE,
            Permission.MISSIONS_VIEW_ASSIGNED,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueTeamRead:
    team = rescue_service.get_rescue_team(db, team_id=team_id)
    return RescueTeamRead.model_validate(team)


@router.get(
    "/{team_id}/history",
    response_model=TeamHistoryResponse,
    summary="Retrieve assignment and status history for a rescue team (OFFICER/ADMIN or team leader)",
)
def get_team_history(
    team_id: uuid.UUID,
    current_user: User = Depends(
        require_permission(
            Permission.RESCUE_OPS_MANAGE,
            Permission.MISSIONS_VIEW_ASSIGNED,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> TeamHistoryResponse:
    history = rescue_service.get_team_history(db, team_id=team_id, current_user=current_user)
    return TeamHistoryResponse.model_validate(history)


@router.patch(
    "/{team_id}/location",
    response_model=RescueTeamRead,
    summary="Update live GPS coordinates for a rescue team (OFFICER/ADMIN or team leader)",
)
def update_team_location(
    team_id: uuid.UUID,
    payload: TeamLocationUpdateRequest,
    current_user: User = Depends(
        require_permission(
            Permission.RESCUE_OPS_MANAGE,
            Permission.MISSIONS_UPDATE_PROGRESS,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueTeamRead:
    team = rescue_service.update_team_location(
        db,
        team_id=team_id,
        current_user=current_user,
        payload=payload,
    )
    return RescueTeamRead.model_validate(team)


@router.patch(
    "/{team_id}/availability",
    response_model=RescueTeamRead,
    summary="Update operational availability for a rescue team (OFFICER/ADMIN or team leader)",
)
def update_team_availability(
    team_id: uuid.UUID,
    payload: TeamAvailabilityUpdateRequest,
    current_user: User = Depends(
        require_permission(
            Permission.RESCUE_OPS_MANAGE,
            Permission.MISSIONS_UPDATE_PROGRESS,
            require_all=False,
        )
    ),
    db: Session = Depends(get_db),
) -> RescueTeamRead:
    team = rescue_service.update_team_availability(
        db,
        team_id=team_id,
        current_user=current_user,
        payload=payload,
    )
    return RescueTeamRead.model_validate(team)


@router.patch(
    "/{team_id}",
    response_model=RescueTeamRead,
    summary="Update a rescue team unit (OFFICER/ADMIN only)",
)
def update_team(
    team_id: uuid.UUID,
    payload: RescueTeamUpdate,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.RESCUE_OPS_MANAGE)),
    db: Session = Depends(get_db),
) -> RescueTeamRead:
    team = rescue_service.update_rescue_team(
        db,
        team_id=team_id,
        current_user=current_user,
        payload=payload,
    )
    return RescueTeamRead.model_validate(team)
