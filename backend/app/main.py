from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth as auth_endpoints
from app.api import priority as priority_endpoints
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.middleware import JWTAuthMiddleware
from app.core.security_headers import SecurityHeadersAndRateLimitMiddleware
from app.database.connection import engine
from app.schemas.health import RootResponse


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Manage application startup and clean shutdown of database pools."""
    yield
    engine.dispose()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Phase 1 Foundation API for the AI-Based Disaster Intelligence and "
            "Rescue Coordination System."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(JWTAuthMiddleware)
    application.add_middleware(SecurityHeadersAndRateLimitMiddleware)

    if settings.backend_cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.backend_cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
        )

    application.include_router(api_router, prefix=settings.api_v1_prefix)
    application.include_router(auth_endpoints.router, prefix="/api/auth", tags=["Authentication"])
    application.include_router(priority_endpoints.router, prefix="/api/priority", tags=["Priority Engine"])

    @application.get("/", response_model=RootResponse, tags=["Root"])
    def read_root(active_settings: Settings = Depends(get_settings)) -> RootResponse:
        return RootResponse(
            message=f"{active_settings.app_name} API is running",
            version=active_settings.app_version,
            docs_url="/docs",
            health_url=f"{active_settings.api_v1_prefix}/health",
        )

    return application


app = create_app()
