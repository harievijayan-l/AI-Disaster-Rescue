from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import status
import jwt
from jwt import InvalidTokenError
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole

password_hasher = PasswordHasher()

APPROVED_JWT_ALGORITHMS = frozenset({"HS256", "HS384", "HS512"})
REQUIRED_JWT_CLAIMS = (
    "sub",
    "role",
    "iat",
    "exp",
    "iss",
    "aud",
    "jti",
    "token_version",
    "token_type",
)
REQUIRED_REFRESH_JWT_CLAIMS = (*REQUIRED_JWT_CLAIMS, "family_id")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2id."""
    if not isinstance(plain_password, str) or not plain_password.strip():
        raise ValueError("Password cannot be blank")
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against an Argon2 hash in constant time."""
    if not plain_password or not hashed_password:
        return False
    try:
        return password_hasher.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_password_rehash(hashed_password: str) -> bool:
    """Check whether an existing Argon2 hash should be upgraded on login."""
    try:
        return password_hasher.check_needs_rehash(hashed_password)
    except InvalidHashError:
        return False


def generate_csrf_token() -> str:
    """Generate a cryptographically secure double-submit CSRF token."""
    return secrets.token_urlsafe(32)


def hash_token_sha256(raw_token: str) -> str:
    """Compute SHA-256 hex digest so raw refresh tokens are never stored in DB."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class TokenValidationError(Exception):
    """Raised when a JWT fails cryptographic, claim, or database checks."""

    def __init__(self, detail: str, status_code: int = status.HTTP_401_UNAUTHORIZED) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class VerifiedTokenPayload:
    """Validated structured claims extracted from a verified access JWT."""

    user_id: uuid.UUID
    role: UserRole
    issued_at: datetime
    expires_at: datetime
    issuer: str
    audience: str
    jti: uuid.UUID
    token_version: int
    token_type: str


@dataclass(frozen=True)
class VerifiedRefreshTokenPayload:
    """Validated structured claims extracted from a verified refresh JWT."""

    user_id: uuid.UUID
    role: UserRole
    issued_at: datetime
    expires_at: datetime
    issuer: str
    audience: str
    jti: uuid.UUID
    family_id: uuid.UUID
    token_version: int
    token_type: str


def _encode_signed_jwt(
    *,
    user_id: uuid.UUID,
    role: UserRole,
    token_version: int,
    token_type: str,
    lifetime: timedelta,
    settings: Settings,
    jti: uuid.UUID | None = None,
    extra_claims: dict[str, str] | None = None,
) -> tuple[str, uuid.UUID, datetime]:
    if settings.jwt_algorithm not in APPROVED_JWT_ALGORITHMS:
        raise ValueError(f"Unsupported JWT signing algorithm: {settings.jwt_algorithm}")
    if token_version < 1:
        raise ValueError("token_version must be >= 1")

    secret = settings.require_jwt_secret()
    now = datetime.now(timezone.utc)
    expires_at = now + lifetime
    token_jti = jti or uuid.uuid4()

    payload = {
        "sub": str(user_id),
        "role": role.value if isinstance(role, UserRole) else UserRole(str(role)).value,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": str(token_jti),
        "token_version": token_version,
        "token_type": token_type,
    }
    if extra_claims:
        payload.update(extra_claims)

    encoded = jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)
    return encoded, token_jti, expires_at


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: UserRole,
    token_version: int,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> str:
    """Sign a short-lived JWT access token with all required standard and security claims."""
    lifetime = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    encoded, _jti, _exp = _encode_signed_jwt(
        user_id=user_id,
        role=role,
        token_version=token_version,
        token_type="access",
        lifetime=lifetime,
        settings=settings,
    )
    return encoded


def create_refresh_token(
    *,
    user_id: uuid.UUID,
    role: UserRole,
    token_version: int,
    settings: Settings,
    family_id: uuid.UUID | None = None,
    jti: uuid.UUID | None = None,
    expires_delta: timedelta | None = None,
) -> tuple[str, uuid.UUID, uuid.UUID, datetime]:
    """Sign a rotation-tracked refresh JWT and return (token, jti, family_id, expires_at)."""
    resolved_family = family_id or uuid.uuid4()
    lifetime = (
        expires_delta
        if expires_delta is not None
        else timedelta(days=settings.refresh_token_expire_days)
    )
    encoded, token_jti, expires_at = _encode_signed_jwt(
        user_id=user_id,
        role=role,
        token_version=token_version,
        token_type="refresh",
        lifetime=lifetime,
        settings=settings,
        jti=jti,
        extra_claims={"family_id": str(resolved_family)},
    )
    return encoded, token_jti, resolved_family, expires_at


def _decode_jwt_claims(
    token: str,
    settings: Settings,
    *,
    required_claims: tuple[str, ...],
    expected_type: str,
) -> tuple[dict, uuid.UUID, uuid.UUID, UserRole, int, datetime, datetime]:
    if not token or not isinstance(token, str) or not token.strip():
        raise TokenValidationError("Missing bearer token")

    if settings.jwt_algorithm not in APPROVED_JWT_ALGORITHMS:
        raise TokenValidationError("Unsupported JWT algorithm configuration")

    try:
        secret = settings.require_jwt_secret()
    except RuntimeError as exc:
        raise TokenValidationError("Authentication service misconfigured") from exc

    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise TokenValidationError("Malformed JWT header") from exc

    if header.get("alg") != settings.jwt_algorithm:
        raise TokenValidationError("Unexpected JWT signing algorithm")

    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            leeway=0,
            options={
                "require": list(required_claims),
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenValidationError("Token has expired") from exc
    except jwt.InvalidIssuerError as exc:
        raise TokenValidationError("Invalid token issuer") from exc
    except jwt.InvalidAudienceError as exc:
        raise TokenValidationError("Invalid token audience") from exc
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or malformed token") from exc

    if claims.get("token_type") != expected_type:
        raise TokenValidationError("Invalid token type")

    try:
        user_id = uuid.UUID(str(claims["sub"]))
        jti = uuid.UUID(str(claims["jti"]))
    except (ValueError, TypeError) as exc:
        raise TokenValidationError("Malformed token subject or jti") from exc

    try:
        role = UserRole(str(claims["role"]))
    except ValueError as exc:
        raise TokenValidationError("Invalid role claim in token") from exc

    token_version = claims.get("token_version")
    if isinstance(token_version, bool) or not isinstance(token_version, int) or token_version < 1:
        raise TokenValidationError("Invalid token_version claim")

    try:
        issued_at = datetime.fromtimestamp(int(claims["iat"]), tz=timezone.utc)
        expires_at = datetime.fromtimestamp(int(claims["exp"]), tz=timezone.utc)
    except (ValueError, TypeError, OverflowError) as exc:
        raise TokenValidationError("Malformed token timestamps") from exc

    return claims, user_id, jti, role, token_version, issued_at, expires_at


def decode_and_validate_access_token(token: str, settings: Settings) -> VerifiedTokenPayload:
    """Verify access JWT signature, algorithm, expiration, issuer, audience, and claims."""
    claims, user_id, jti, role, token_version, issued_at, expires_at = _decode_jwt_claims(
        token,
        settings,
        required_claims=REQUIRED_JWT_CLAIMS,
        expected_type="access",
    )
    return VerifiedTokenPayload(
        user_id=user_id,
        role=role,
        issued_at=issued_at,
        expires_at=expires_at,
        issuer=str(claims["iss"]),
        audience=str(claims["aud"]),
        jti=jti,
        token_version=token_version,
        token_type=str(claims["token_type"]),
    )


def decode_and_validate_refresh_token(token: str, settings: Settings) -> VerifiedRefreshTokenPayload:
    """Verify refresh JWT signature, algorithm, expiration, issuer, audience, and family_id."""
    claims, user_id, jti, role, token_version, issued_at, expires_at = _decode_jwt_claims(
        token,
        settings,
        required_claims=REQUIRED_REFRESH_JWT_CLAIMS,
        expected_type="refresh",
    )
    try:
        family_id = uuid.UUID(str(claims["family_id"]))
    except (ValueError, TypeError) as exc:
        raise TokenValidationError("Malformed refresh token family_id") from exc

    return VerifiedRefreshTokenPayload(
        user_id=user_id,
        role=role,
        issued_at=issued_at,
        expires_at=expires_at,
        issuer=str(claims["iss"]),
        audience=str(claims["aud"]),
        jti=jti,
        family_id=family_id,
        token_version=token_version,
        token_type=str(claims["token_type"]),
    )


def authenticate_token_against_db(
    token: str,
    db: Session,
    settings: Settings,
) -> tuple[User, VerifiedTokenPayload]:
    """Validate JWT claims and verify active user status & token_version in database."""
    payload = decode_and_validate_access_token(token, settings)

    user = db.get(User, payload.user_id)
    if user is None:
        raise TokenValidationError("User associated with token no longer exists")

    if not user.is_active:
        raise TokenValidationError(
            "User account is inactive",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if payload.token_version != user.token_version:
        raise TokenValidationError("Token has been revoked")

    if payload.role != user.role:
        raise TokenValidationError("Token role claim is out of sync; re-authentication required")

    return user, payload


def revoke_user_sessions(db: Session, user: User) -> None:
    """Increment user.token_version and revoke all active refresh tokens in database."""
    now = datetime.now(timezone.utc)
    user.token_version += 1
    db.add(user)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.is_revoked.is_(False))
        .values(is_revoked=True, revoked_at=now)
    )
