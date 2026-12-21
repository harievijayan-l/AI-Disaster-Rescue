from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.permissions import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthSessionResponse,
    LoginRequest,
    LogoutResponse,
    UserPublicRegister,
)
from app.services.auth_service import (
    authenticate_user_login,
    build_authenticated_me,
    logout_authenticated_user,
    register_public_user,
    rotate_refresh_session,
)

router = APIRouter()


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Public user registration (CITIZEN or RESCUE_MEMBER only)",
)
def register_user(
    payload: UserPublicRegister,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    """Create a new user with Argon2id password hashing and issue rotated session cookies."""
    return register_public_user(payload, response, db, settings)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    summary="Authenticate user and issue HttpOnly access + refresh cookies and CSRF token",
)
def login_user(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    """Verify Argon2 password against database, mint rotated token pair in HttpOnly cookies."""
    return authenticate_user_login(payload, response, db, settings)


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    summary="Rotate refresh token and issue new access/refresh HttpOnly cookies (with reuse detection)",
)
def refresh_session_tokens(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    """Validate HttpOnly refresh cookie, enforce CSRF, detect reuse, and rotate tokens."""
    return rotate_refresh_session(request, response, db, settings)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke active JWT & refresh tokens and clear browser cookies",
)
def logout_user(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    """Increment token_version, revoke all refresh tokens, and clear session cookies."""
    return logout_authenticated_user(response, current_user, db, settings)


@router.get(
    "/me",
    response_model=AuthSessionResponse,
    summary="Validate current access token and return safe user profile",
)
def get_authenticated_me(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    """Return verified safe user profile; ensures CSRF cookie is present for cookie sessions."""
    return build_authenticated_me(request, response, current_user, settings)
