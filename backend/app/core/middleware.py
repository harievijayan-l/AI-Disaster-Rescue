from contextlib import contextmanager
import secrets

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import Settings, get_settings
from app.core.security import TokenValidationError, authenticate_token_against_db
from app.database.connection import get_db

UNSAFE_HTTP_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _extract_bearer_token(auth_header: str) -> str:
    parts = auth_header.strip().split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise TokenValidationError("Malformed Authorization header; expected Bearer token")
    return parts[1]


def verify_cookie_csrf(request: Request, settings: Settings) -> None:
    """Enforce double-submit CSRF cookie/header match and Origin check on unsafe methods."""
    if request.method.upper() not in UNSAFE_HTTP_METHODS:
        return

    origin = request.headers.get("Origin")
    if origin and settings.backend_cors_origins and origin not in settings.backend_cors_origins:
        raise TokenValidationError(
            "CSRF verification failed: untrusted request origin",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
    csrf_header = request.headers.get(settings.csrf_header_name)
    if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
        raise TokenValidationError(
            "CSRF verification failed: missing or invalid CSRF token",
            status_code=status.HTTP_403_FORBIDDEN,
        )


@contextmanager
def _resolve_db_session(request: Request):
    db_provider = request.app.dependency_overrides.get(get_db, get_db)
    with contextmanager(db_provider)() as db:
        yield db


class JWTAuthMiddleware(BaseHTTPMiddleware):
    """Validate Bearer JWTs or HttpOnly auth cookies (with CSRF protection) on incoming requests."""

    async def dispatch(self, request: Request, call_next):
        request.state.current_user = None
        request.state.token_payload = None
        request.state.auth_source = None

        settings_provider = request.app.dependency_overrides.get(get_settings, get_settings)
        settings = settings_provider()

        auth_header = request.headers.get("Authorization")
        cookie_token = request.cookies.get(settings.access_cookie_name)
        refresh_cookie = request.cookies.get(settings.refresh_cookie_name)
        path = request.url.path

        auth_entry_paths = {
            f"{settings.api_v1_prefix}/auth/login",
            f"{settings.api_v1_prefix}/auth/register",
            "/api/auth/login",
            "/api/auth/register",
        }
        refresh_paths = {
            f"{settings.api_v1_prefix}/auth/refresh",
            "/api/auth/refresh",
        }

        try:
            if auth_header is not None:
                token = _extract_bearer_token(auth_header)
                with _resolve_db_session(request) as db:
                    user, payload = authenticate_token_against_db(token, db, settings)
                request.state.current_user = user
                request.state.token_payload = payload
                request.state.auth_source = "bearer"
            elif path in refresh_paths:
                if refresh_cookie or cookie_token:
                    verify_cookie_csrf(request, settings)
            elif cookie_token and path not in auth_entry_paths:
                verify_cookie_csrf(request, settings)
                with _resolve_db_session(request) as db:
                    user, payload = authenticate_token_against_db(cookie_token, db, settings)
                request.state.current_user = user
                request.state.token_payload = payload
                request.state.auth_source = "cookie"
        except TokenValidationError as exc:
            headers = (
                {"WWW-Authenticate": "Bearer"}
                if exc.status_code == status.HTTP_401_UNAUTHORIZED
                else {}
            )
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=headers,
            )

        return await call_next(request)
