from datetime import datetime, timezone
import secrets
import uuid

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.middleware import verify_cookie_csrf
from app.core.permissions import get_permissions_for_role
from app.core.security import (
    TokenValidationError,
    create_access_token,
    create_refresh_token,
    decode_and_validate_refresh_token,
    generate_csrf_token,
    hash_password,
    hash_token_sha256,
    needs_password_rehash,
    revoke_user_sessions,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.schemas.auth import (
    AuthSessionResponse,
    LoginRequest,
    LogoutResponse,
    UserPublicRegister,
    UserRead,
)

_DUMMY_ARGON2_HASH = hash_password("dummy-timing-guard-password-never-matches")

ROLE_LANDING_ROUTES: dict[UserRole, str] = {
    UserRole.ADMIN: "/admin",
    UserRole.OFFICER: "/officer",
    UserRole.RESCUE_MEMBER: "/rescue",
    UserRole.CITIZEN: "/citizen",
}


def get_landing_route_for_role(role: UserRole) -> str:
    """Return canonical landing route path for a verified UserRole."""
    return ROLE_LANDING_ROUTES.get(role, "/login")


def issue_session_cookies(
    response: Response,
    user: User,
    settings: Settings,
    db: Session,
    *,
    family_id: uuid.UUID | None = None,
) -> tuple[str, uuid.UUID]:
    """Mint access/refresh JWT pair, store refresh hash in DB, and set HttpOnly + CSRF cookies."""
    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        settings=settings,
    )
    refresh_token, refresh_jti, resolved_family, refresh_exp = create_refresh_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        settings=settings,
        family_id=family_id,
    )
    csrf_token = generate_csrf_token()

    db.add(
        RefreshToken(
            id=refresh_jti,
            user_id=user.id,
            family_id=resolved_family,
            token_hash=hash_token_sha256(refresh_token),
            token_version=user.token_version,
            is_revoked=False,
            expires_at=refresh_exp,
        )
    )

    access_max_age = settings.access_token_expire_minutes * 60
    refresh_max_age = settings.refresh_token_expire_days * 86400

    response.set_cookie(
        key=settings.access_cookie_name,
        value=access_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=access_max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=refresh_max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=refresh_max_age,
        path="/",
    )
    return csrf_token, refresh_jti


def clear_session_cookies(response: Response, settings: Settings) -> None:
    """Clear access, refresh, and CSRF cookies from browser."""
    for cookie_name in (
        settings.access_cookie_name,
        settings.refresh_cookie_name,
        settings.csrf_cookie_name,
    ):
        response.delete_cookie(
            key=cookie_name,
            path="/",
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
        )


def build_session_payload(user: User, csrf_token: str | None) -> AuthSessionResponse:
    """Build safe session response containing user projection, permissions, and redirect target."""
    permissions = sorted(p.value for p in get_permissions_for_role(user.role))
    return AuthSessionResponse(
        user=UserRead.model_validate(user),
        permissions=permissions,
        redirect_to=get_landing_route_for_role(user.role),
        csrf_token=csrf_token,
    )


def register_public_user(
    payload: UserPublicRegister,
    response: Response,
    db: Session,
    settings: Settings,
) -> AuthSessionResponse:
    """Register a CITIZEN or RESCUE_MEMBER account with Argon2id hashing and issue session cookies."""
    allowed_role = User.ensure_public_registration_role(payload.role)

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=allowed_role,
        is_active=True,
        is_verified=False,
        token_version=1,
    )
    db.add(user)
    db.flush()

    csrf_token, _refresh_jti = issue_session_cookies(response, user, settings, db)
    db.commit()
    db.refresh(user)
    return build_session_payload(user, csrf_token)


def authenticate_user_login(
    payload: LoginRequest,
    response: Response,
    db: Session,
    settings: Settings,
) -> AuthSessionResponse:
    """Verify credentials with Argon2id and issue HttpOnly access/refresh cookies."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        verify_password(payload.password, _DUMMY_ARGON2_HASH)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    if needs_password_rehash(user.hashed_password):
        user.hashed_password = hash_password(payload.password)

    csrf_token, _refresh_jti = issue_session_cookies(response, user, settings, db)
    db.commit()
    db.refresh(user)
    return build_session_payload(user, csrf_token)


def rotate_refresh_session(
    request: Request,
    response: Response,
    db: Session,
    settings: Settings,
) -> AuthSessionResponse:
    """Validate refresh cookie, enforce CSRF, detect reuse, and rotate token family."""
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token cookie is missing",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        verify_cookie_csrf(request, settings)
        payload = decode_and_validate_refresh_token(raw_refresh, settings)
    except TokenValidationError as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            clear_session_cookies(response, settings)
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
            headers={"WWW-Authenticate": "Bearer"}
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else None,
        ) from exc

    db_token = db.get(RefreshToken, payload.jti)
    if db_token is None or not secrets.compare_digest(
        db_token.token_hash, hash_token_sha256(raw_refresh)
    ):
        clear_session_cookies(response, settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get(User, payload.user_id)
    if user is None:
        clear_session_cookies(response, settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User associated with token no longer exists",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        clear_session_cookies(response, settings)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    if payload.token_version != user.token_version or payload.role != user.role:
        if not db_token.is_revoked:
            db_token.is_revoked = True
            db_token.revoked_at = datetime.now(timezone.utc)
            db.commit()
        clear_session_cookies(response, settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if db_token.is_revoked or db_token.replaced_by_jti is not None:
        now = datetime.now(timezone.utc)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == db_token.family_id)
            .values(is_revoked=True, revoked_at=now)
        )
        user.token_version += 1
        db.add(user)
        db.commit()
        clear_session_cookies(response, settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected; entire session family revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )

    csrf_token, new_jti = issue_session_cookies(
        response,
        user,
        settings,
        db,
        family_id=db_token.family_id,
    )
    db_token.is_revoked = True
    db_token.revoked_at = datetime.now(timezone.utc)
    db_token.replaced_by_jti = new_jti
    db.add(db_token)
    db.commit()
    db.refresh(user)

    return build_session_payload(user, csrf_token)


def logout_authenticated_user(
    response: Response,
    current_user: User,
    db: Session,
    settings: Settings,
) -> LogoutResponse:
    """Revoke active tokens server-side and clear browser cookies."""
    revoke_user_sessions(db, current_user)
    db.commit()
    clear_session_cookies(response, settings)
    return LogoutResponse(detail="Logged out successfully")


def build_authenticated_me(
    request: Request,
    response: Response,
    current_user: User,
    settings: Settings,
) -> AuthSessionResponse:
    """Return safe profile and ensure CSRF cookie exists for cookie-backed sessions."""
    csrf_token = request.cookies.get(settings.csrf_cookie_name)
    if not csrf_token and request.cookies.get(settings.access_cookie_name):
        csrf_token = generate_csrf_token()
        response.set_cookie(
            key=settings.csrf_cookie_name,
            value=csrf_token,
            httponly=False,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            max_age=settings.refresh_token_expire_days * 86400,
            path="/",
        )
    return build_session_payload(current_user, csrf_token)
