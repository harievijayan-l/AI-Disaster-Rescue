from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import (
    Permission,
    get_permissions_for_role,
    require_permission,
    require_role,
)
from app.database.connection import get_db
from app.models import (
    AssignmentStatus,
    DisasterEvent,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    User,
    UserRole,
)
from app.schemas.auth import (
    AdminDashboardResponse,
    CitizenDashboardResponse,
    OfficerDashboardResponse,
    RescueDashboardResponse,
    UserRead,
)

router = APIRouter()


def _perms(role: UserRole) -> list[str]:
    return sorted(p.value for p in get_permissions_for_role(role))


@router.get(
    "/admin",
    response_model=AdminDashboardResponse,
    summary="Admin dashboard overview backed by real user counts",
)
def get_admin_dashboard(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.SYSTEM_MANAGE)),
    db: Session = Depends(get_db),
) -> AdminDashboardResponse:
    total_users = db.scalar(select(func.count(User.id))) or 0
    active_users = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0

    role_counts: dict[str, int] = {r.value: 0 for r in UserRole}
    rows = db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all()
    for role, count in rows:
        key = role.value if isinstance(role, UserRole) else str(role)
        role_counts[key] = int(count)

    return AdminDashboardResponse(
        user=UserRead.model_validate(current_user),
        permissions=_perms(current_user.role),
        total_users=int(total_users),
        active_users=int(active_users),
        role_counts=role_counts,
    )


@router.get(
    "/officer",
    response_model=OfficerDashboardResponse,
    summary="Disaster Management Officer dashboard summary",
)
def get_officer_dashboard(
    current_user: User = Depends(require_role(UserRole.OFFICER)),
    _perm: User = Depends(require_permission(Permission.DISASTER_REPORTS_VIEW_ALL)),
    db: Session = Depends(get_db),
) -> OfficerDashboardResponse:
    active_rescue_members = (
        db.scalar(
            select(func.count(User.id)).where(
                User.role == UserRole.RESCUE_MEMBER,
                User.is_active.is_(True),
            )
        )
        or 0
    )
    active_citizens = (
        db.scalar(
            select(func.count(User.id)).where(
                User.role == UserRole.CITIZEN,
                User.is_active.is_(True),
            )
        )
        or 0
    )
    disaster_reports_count = db.scalar(select(func.count(DisasterEvent.id))) or 0
    rescue_operations_count = (
        db.scalar(
            select(func.count(RescueAssignment.id)).where(
                RescueAssignment.status.notin_(
                    [AssignmentStatus.COMPLETED, AssignmentStatus.ABORTED]
                )
            )
        )
        or 0
    )

    return OfficerDashboardResponse(
        user=UserRead.model_validate(current_user),
        permissions=_perms(current_user.role),
        active_rescue_members=int(active_rescue_members),
        active_citizens=int(active_citizens),
        disaster_reports_count=int(disaster_reports_count),
        rescue_operations_count=int(rescue_operations_count),
    )


@router.get(
    "/rescue",
    response_model=RescueDashboardResponse,
    summary="Rescue Team dashboard summary",
)
def get_rescue_dashboard(
    current_user: User = Depends(require_role(UserRole.RESCUE_MEMBER)),
    _perm: User = Depends(require_permission(Permission.MISSIONS_VIEW_ASSIGNED)),
    db: Session = Depends(get_db),
) -> RescueDashboardResponse:
    assigned_missions_count = (
        db.scalar(
            select(func.count(RescueAssignment.id))
            .join(RescueAssignment.rescue_team)
            .where(
                RescueTeam.leader_id == current_user.id,
                RescueAssignment.status.notin_(
                    [AssignmentStatus.COMPLETED, AssignmentStatus.ABORTED]
                ),
            )
        )
        or 0
    )
    completed_reports_count = (
        db.scalar(
            select(func.count(RescueAssignment.id))
            .join(RescueAssignment.rescue_team)
            .where(
                RescueTeam.leader_id == current_user.id,
                RescueAssignment.status == AssignmentStatus.COMPLETED,
            )
        )
        or 0
    )

    return RescueDashboardResponse(
        user=UserRead.model_validate(current_user),
        permissions=_perms(current_user.role),
        assigned_missions_count=int(assigned_missions_count),
        completed_reports_count=int(completed_reports_count),
    )


@router.get(
    "/citizen",
    response_model=CitizenDashboardResponse,
    summary="Citizen dashboard summary",
)
def get_citizen_dashboard(
    current_user: User = Depends(require_role(UserRole.CITIZEN)),
    _perm: User = Depends(require_permission(Permission.DISASTER_REPORTS_VIEW_OWN)),
    db: Session = Depends(get_db),
) -> CitizenDashboardResponse:
    own_reports_count = (
        db.scalar(
            select(func.count(DisasterEvent.id)).where(
                DisasterEvent.reported_by_id == current_user.id
            )
        )
        or 0
    )
    own_requests_count = (
        db.scalar(
            select(func.count(SOSRequest.id)).where(SOSRequest.requester_id == current_user.id)
        )
        or 0
    )

    return CitizenDashboardResponse(
        user=UserRead.model_validate(current_user),
        permissions=_perms(current_user.role),
        own_reports_count=int(own_reports_count),
        own_requests_count=int(own_requests_count),
    )
