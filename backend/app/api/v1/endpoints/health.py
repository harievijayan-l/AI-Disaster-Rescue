from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.connection import check_database_health, get_db
from app.schemas.health import DatabaseHealth, HealthResponse

router = APIRouter()


def _build_health_payload(db: Session, settings: Settings) -> HealthResponse:
    db_diagnostics = check_database_health(db)
    db_health = DatabaseHealth(**db_diagnostics)
    overall_status = "ok" if db_health.status == "connected" else "degraded"
    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp_utc=datetime.now(timezone.utc),
        database=db_health,
    )


@router.get(
    "",
    response_model=HealthResponse,
    summary="Service liveness and database diagnostics",
)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service status and live database connectivity details."""
    return _build_health_payload(db, settings)


@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": HealthResponse,
            "description": "Service is running, but the configured database is unreachable.",
        }
    },
    summary="Strict readiness check (requires active database connection)",
)
def readiness_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse | JSONResponse:
    """Return HTTP 200 when database is reachable, or HTTP 503 when unavailable."""
    payload = _build_health_payload(db, settings)
    if payload.database.status != "connected":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(mode="json"),
        )
    return payload
