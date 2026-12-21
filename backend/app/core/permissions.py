from collections.abc import Callable, Collection, Iterable
from enum import Enum
import inspect
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.middleware import verify_cookie_csrf
from app.core.security import TokenValidationError, authenticate_token_against_db
from app.database.connection import get_db
from app.models.user import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


class Permission(str, Enum):
    """Fine-grained backend permissions for disaster management modules."""

    # ADMIN permissions
    USERS_MANAGE = "users:manage"
    STAFF_ROLES_ASSIGN = "users:assign_staff_roles"
    SYSTEM_MANAGE = "system:manage"

    # OFFICER permissions
    DISASTER_REPORTS_VIEW_ALL = "disaster_reports:view_all"
    DISASTER_REPORTS_VERIFY = "disaster_reports:verify"
    RESCUE_OPS_MANAGE = "rescue_operations:manage"
    RESCUE_TEAMS_ASSIGN = "rescue_teams:assign"

    # RESCUE_MEMBER permissions
    MISSIONS_VIEW_ASSIGNED = "missions:view_assigned"
    MISSIONS_UPDATE_PROGRESS = "missions:update_progress"
    MISSIONS_SUBMIT_COMPLETION = "missions:submit_completion"

    # CITIZEN permissions
    DISASTER_REPORTS_CREATE = "disaster_reports:create"
    DISASTER_REPORTS_VIEW_OWN = "disaster_reports:view_own"
    REQUESTS_TRACK_OWN = "requests:track_own"


# Deny-by-default explicit role-to-permission matrix.
# ADMIN manages all system modules and therefore holds all system permissions.
ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.ADMIN: frozenset(Permission),
    UserRole.OFFICER: frozenset(
        {
            Permission.DISASTER_REPORTS_VIEW_ALL,
            Permission.DISASTER_REPORTS_VERIFY,
            Permission.RESCUE_OPS_MANAGE,
            Permission.RESCUE_TEAMS_ASSIGN,
        }
    ),
    UserRole.RESCUE_MEMBER: frozenset(
        {
            Permission.MISSIONS_VIEW_ASSIGNED,
            Permission.MISSIONS_UPDATE_PROGRESS,
            Permission.MISSIONS_SUBMIT_COMPLETION,
        }
    ),
    UserRole.CITIZEN: frozenset(
        {
            Permission.DISASTER_REPORTS_CREATE,
            Permission.DISASTER_REPORTS_VIEW_OWN,
            Permission.REQUESTS_TRACK_OWN,
        }
    ),
}


def get_permissions_for_role(role: UserRole) -> frozenset[Permission]:
    """Return granted permissions for a role; defaults to empty set (deny by default)."""
    return ROLE_PERMISSIONS.get(role, frozenset())


def has_permission(user: User, permission: Permission) -> bool:
    """Return True only if the active user's database role grants the permission."""
    if not user.is_active:
        return False
    return permission in get_permissions_for_role(user.role)


def verify_resource_ownership(
    current_user: User,
    owner_id: uuid.UUID,
    *,
    allow_roles: Iterable[UserRole] = (),
) -> None:
    """Prevent IDOR by requiring resource ownership or an explicitly authorized oversight role."""
    if current_user.id == owner_id:
        return
    if current_user.role in frozenset(allow_roles):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: you do not own this resource",
    )


def verify_mission_assignment(
    current_user: User,
    assigned_member_ids: Collection[uuid.UUID],
    *,
    allow_roles: Iterable[UserRole] = (UserRole.OFFICER, UserRole.ADMIN),
) -> None:
    """Prevent horizontal IDOR on rescue missions by verifying member assignment or oversight role."""
    if current_user.role in frozenset(allow_roles):
        return
    if current_user.role == UserRole.RESCUE_MEMBER and current_user.id in assigned_member_ids:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: mission is not assigned to your unit",
    )


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Reusable FastAPI dependency enforcing valid Bearer or HttpOnly cookie JWT + active DB user."""
    cached_user = getattr(request.state, "current_user", None)
    if isinstance(cached_user, User):
        if not cached_user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive",
            )
        return cached_user

    token: str | None = None
    via_cookie = False

    if credentials is not None and credentials.scheme.lower() == "bearer" and credentials.credentials:
        token = credentials.credentials
    else:
        cookie_val = request.cookies.get(settings.access_cookie_name)
        if cookie_val:
            token = cookie_val
            via_cookie = True

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        if via_cookie:
            verify_cookie_csrf(request, settings)
        user, payload = authenticate_token_against_db(token, db, settings)
    except TokenValidationError as exc:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else None
        )
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
            headers=headers,
        ) from exc

    request.state.current_user = user
    request.state.token_payload = payload
    return user


def require_role(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Deny-by-default dependency restricting access strictly to allowed_roles from DB user."""
    if not allowed_roles:
        raise ValueError("require_role() requires at least one allowed UserRole")
    allowed_set = frozenset(allowed_roles)

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this resource",
            )
        return current_user

    return role_checker


require_roles = require_role


def require_permission(
    *required_permissions: Permission,
    require_all: bool = True,
) -> Callable[[User], User]:
    """Deny-by-default dependency verifying fine-grained backend permissions."""
    if not required_permissions:
        raise ValueError("require_permission() requires at least one Permission")
    required_set = frozenset(required_permissions)

    def permission_checker(current_user: User = Depends(get_current_user)) -> User:
        granted = get_permissions_for_role(current_user.role)
        if not granted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied by default: role has no permissions",
            )

        is_authorized = (
            required_set.issubset(granted)
            if require_all
            else bool(required_set.intersection(granted))
        )
        if not is_authorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return current_user

    return permission_checker


def require_owner_or_roles(
    resolve_owner_id: Callable[..., uuid.UUID | None],
    *allow_roles: UserRole,
) -> Callable[..., User]:
    """Reusable IDOR guard dependency resolving resource owner_id and verifying ownership."""

    async def ownership_checker(
        request: Request,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        result = resolve_owner_id(request=request, db=db, current_user=current_user)
        if inspect.isawaitable(result):
            owner_id = await result
        else:
            owner_id = result

        if owner_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resource not found",
            )

        verify_resource_ownership(current_user, owner_id, allow_roles=allow_roles)
        return current_user

    return ownership_checker
