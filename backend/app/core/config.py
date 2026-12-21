import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote_plus

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Validated application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(
        default="AI-Based Disaster Intelligence and Rescue Coordination System",
        min_length=1,
    )
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_version: str = Field(default="0.1.0", min_length=1)
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^/.*")

    backend_cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    postgres_host: str = Field(default="localhost", min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(default="disaster_rescue", min_length=1)
    postgres_user: str = Field(default="disaster_admin", min_length=1)
    postgres_password: str = Field(default="change_me_local_password", min_length=1)
    database_url: str | None = None

    jwt_secret_key: str | None = Field(default=None)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = Field(default="disaster-rescue-api", min_length=1)
    jwt_audience: str = Field(default="disaster-rescue-clients", min_length=1)
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)

    access_cookie_name: str = Field(default="access_token", min_length=1)
    refresh_cookie_name: str = Field(default="refresh_token", min_length=1)
    csrf_cookie_name: str = Field(default="csrf_token", min_length=1)
    csrf_header_name: str = Field(default="X-CSRF-Token", min_length=1)
    cookie_secure: bool = True
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    rate_limit_auth_per_minute: int = Field(default=60, ge=0, le=10000)

    @model_validator(mode="after")
    def validate_cookie_samesite_pair(self) -> "Settings":
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE='none' requires COOKIE_SECURE=true")
        return self

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_strength(cls, value: str | None) -> str | None:
        """Ensure JWT_SECRET_KEY, when provided, is strong and non-placeholder."""
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        lowered = stripped.lower()
        forbidden_markers = ("replace-with-", "changeme", "secret", "example", "default")
        if len(stripped) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long")
        if any(lowered.startswith(marker) or lowered == marker for marker in forbidden_markers):
            raise ValueError("JWT_SECRET_KEY cannot use a weak or placeholder value")
        return stripped

    def require_jwt_secret(self) -> str:
        """Return configured JWT_SECRET_KEY or fail closed if missing."""
        if not self.jwt_secret_key:
            raise RuntimeError(
                "JWT_SECRET_KEY is not configured in environment variables or .env"
            )
        return self.jwt_secret_key

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Accept either a JSON list string or comma-separated origins from env."""
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        raise ValueError("BACKEND_CORS_ORIGINS must be a list or comma-separated string")

    @property
    def sqlalchemy_database_uri(self) -> str:
        """Return explicit DATABASE_URL when provided, else construct PostgreSQL DSN."""
        if self.database_url and self.database_url.strip():
            return self.database_url.strip()
        user = quote_plus(self.postgres_user)
        password = quote_plus(self.postgres_password)
        db_name = quote_plus(self.postgres_db)
        return (
            f"postgresql+pg8000://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{db_name}"
        )

    @property
    def database_target_summary(self) -> str:
        """Return a credential-safe database connection string for diagnostics."""
        return make_url(self.sqlalchemy_database_uri).render_as_string(hide_password=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance so env parsing happens once per process."""
    return Settings()
