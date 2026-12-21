import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import Permission, require_permission, require_role
from app.core.security import revoke_user_sessions
from app.database.connection import get_db
from app.models.user import User, UserRole
from app.schemas.auth import UserRead, UserRoleUpdateRequest, UserStatusUpdateRequest

router = APIRouter()


@router.get(
    "",
    response_model=list[UserRead],
    summary="List all registered users (ADMIN only)",
)
def list_users(
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[UserRead]:
    """Return all user accounts without exposing hashed passwords."""
    users = db.scalars(select(User).order_by(User.created_at.desc())).all()
    return [UserRead.model_validate(u) for u in users]


@router.patch(
    "/{user_id}/role",
    response_model=UserRead,
    summary="Assign a user role (ADMIN only)",
)
def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdateRequest,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.STAFF_ROLES_ASSIGN)),
    db: Session = Depends(get_db),
) -> UserRead:
    """Assign staff/citizen role and increment token_version so old tokens are revoked."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.id == admin_user.id and payload.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot demote their own active account",
        )

    target.role = payload.role
    revoke_user_sessions(db, target)
    db.commit()
    db.refresh(target)
    return UserRead.model_validate(target)


@router.patch(
    "/{user_id}/status",
    response_model=UserRead,
    summary="Activate or suspend a user account (ADMIN only)",
)
def update_user_status(
    user_id: uuid.UUID,
    payload: UserStatusUpdateRequest,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    _perm: User = Depends(require_permission(Permission.USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserRead:
    """Enable/disable user account and revoke existing tokens when deactivated."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.id == admin_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot deactivate their own active account",
        )

    target.is_active = payload.is_active
    if not payload.is_active:
        revoke_user_sessions(db, target)
    else:
        db.add(target)
    db.commit()
    db.refresh(target)
    return UserRead.model_validate(target)
