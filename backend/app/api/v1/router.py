from fastapi import APIRouter

from app.api import auth, priority
from app.api.v1.endpoints import (
    analytics,
    dashboards,
    disasters,
    health,
    locations,
    map as gis_map,
    notifications,
    offline_sim,
    rescue_assignments,
    rescue_teams,
    sos,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router, prefix="/health", tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(dashboards.router, prefix="/dashboards", tags=["Dashboards"])
api_router.include_router(locations.router, prefix="/locations", tags=["Locations"])
api_router.include_router(disasters.router, prefix="/disasters", tags=["Disaster Events"])
api_router.include_router(sos.router, prefix="/sos", tags=["SOS Requests"])
api_router.include_router(rescue_teams.router, prefix="/rescue-teams", tags=["Rescue Teams"])
api_router.include_router(
    rescue_assignments.router,
    prefix="/assignments",
    tags=["Rescue Assignments"],
)
api_router.include_router(
    notifications.router,
    prefix="/notifications",
    tags=["Notifications"],
)
api_router.include_router(
    priority.router,
    prefix="/priority",
    tags=["Priority Engine"],
)
api_router.include_router(
    gis_map.router,
    prefix="/map",
    tags=["GIS Map"],
)
api_router.include_router(
    analytics.router,
    prefix="/analytics",
    tags=["Analytics"],
)
api_router.include_router(
    offline_sim.router,
    prefix="/offline-sim",
    tags=["Offline Communication Simulation"],
)
