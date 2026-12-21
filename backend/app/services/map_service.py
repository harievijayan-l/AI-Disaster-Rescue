"""GIS map aggregation service with strict coordinate validation and citizen privacy."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    DisasterEvent,
    PriorityCategory,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    User,
    UserRole,
)
from app.services.priority_service import list_prioritized_sos_requests

PRIORITY_COLORS: dict[str, str] = {
    PriorityCategory.CRITICAL.value: "#ef4444",  # Red
    PriorityCategory.HIGH.value: "#f97316",      # Orange
    PriorityCategory.MEDIUM.value: "#eab308",    # Yellow
    PriorityCategory.LOW.value: "#22c55e",       # Green
}

SEVERITY_TO_PRIORITY_COLOR: dict[str, str] = {
    "CRITICAL": "#ef4444",
    "HIGH": "#f97316",
    "MEDIUM": "#eab308",
    "LOW": "#22c55e",
}


class MapMarkerItem(BaseModel):
    """Privacy-safe GIS marker payload."""

    id: str
    code: str
    layer_type: str  # disaster | sos | team
    title: str
    category: str
    priority: str
    marker_color: str
    status: str
    latitude: float
    longitude: float
    timestamp: datetime | None = None
    location_name: str | None = None
    details: dict[str, Any]


class GisMapDataResponse(BaseModel):
    disasters: list[MapMarkerItem]
    sos_requests: list[MapMarkerItem]
    rescue_teams: list[MapMarkerItem]
    invalid_or_missing_coords_count: int
    legend: dict[str, str]


def _valid_coords(lat: Any, lon: Any) -> tuple[float, float] | None:
    if lat is None or lon is None:
        return None
    try:
        f_lat = float(lat)
        f_lon = float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= f_lat <= 90.0 and -180.0 <= f_lon <= 180.0):
        return None
    return (round(f_lat, 6), round(f_lon, 6))


def build_gis_map_data(
    db: Session,
    *,
    current_user: User,
    priority_filter: PriorityCategory | None = None,
    category_filter: str | None = None,
    status_filter: str | None = None,
    search: str | None = None,
) -> GisMapDataResponse:
    """Aggregate disasters, SOS requests, and rescue teams with privacy & coord checks."""
    invalid_count = 0
    q_norm = search.strip().lower() if search and search.strip() else ""
    cat_norm = category_filter.strip().lower() if category_filter and category_filter.strip() else ""
    status_norm = status_filter.strip().upper() if status_filter and status_filter.strip() else ""

    # 1. Disaster Event Markers
    disaster_stmt = select(DisasterEvent).options(joinedload(DisasterEvent.location))
    if current_user.role == UserRole.CITIZEN:
        disaster_stmt = disaster_stmt.where(
            (DisasterEvent.is_verified.is_(True))
            | (DisasterEvent.reported_by_id == current_user.id)
        )
    elif current_user.role == UserRole.RESCUE_MEMBER:
        disaster_stmt = disaster_stmt.where(DisasterEvent.is_verified.is_(True))

    disaster_markers: list[MapMarkerItem] = []
    for event in db.scalars(disaster_stmt).unique().all():
        coords = (
            _valid_coords(event.location.latitude, event.location.longitude)
            if event.location
            else None
        )
        if coords is None:
            invalid_count += 1
            continue
        sev = event.severity.value
        if priority_filter and sev != priority_filter.value:
            continue
        if cat_norm and cat_norm not in event.disaster_type.value.lower() and cat_norm not in event.title.lower():
            continue
        if status_norm and event.status.value != status_norm:
            continue
        if q_norm and q_norm not in f"{event.event_code} {event.title} {event.location.city}".lower():
            continue

        disaster_markers.append(
            MapMarkerItem(
                id=str(event.id),
                code=event.event_code,
                layer_type="disaster",
                title=event.title,
                category=event.disaster_type.value,
                priority=sev,
                marker_color=SEVERITY_TO_PRIORITY_COLOR.get(sev, "#94a3b8"),
                status=event.status.value,
                latitude=coords[0],
                longitude=coords[1],
                timestamp=event.occurred_at,
                location_name=f"{event.location.name}, {event.location.city}" if event.location else None,
                details={
                    "affected_population_estimate": event.affected_population_estimate,
                    "is_verified": event.is_verified,
                },
            )
        )

    # 2. SOS Markers (strictly privacy-safe — never expose citizen email, phone, or password!)
    sos_markers: list[MapMarkerItem] = []
    prioritized_items = list_prioritized_sos_requests(
        db,
        category=priority_filter,
        search=search,
    )

    # Build owner/assignment lookup for RBAC filtering on SOS markers
    sos_ids = [item.sos_id for item in prioritized_items]
    sos_owner_map: dict[Any, Any] = {}
    sos_coord_map: dict[Any, tuple[float, float] | None] = {}
    assigned_sos_for_leader: set[Any] = set()

    if sos_ids:
        sos_records = db.scalars(
            select(SOSRequest)
            .where(SOSRequest.id.in_(sos_ids))
            .options(joinedload(SOSRequest.location))
        ).unique().all()
        for rec in sos_records:
            sos_owner_map[rec.id] = rec.requester_id
            sos_coord_map[rec.id] = (
                _valid_coords(rec.location.latitude, rec.location.longitude)
                if rec.location
                else None
            )

        if current_user.role == UserRole.RESCUE_MEMBER:
            rows = db.scalars(
                select(RescueAssignment.sos_request_id)
                .join(RescueAssignment.rescue_team)
                .where(RescueTeam.leader_id == current_user.id)
            ).all()
            assigned_sos_for_leader = set(rows)

    for item in prioritized_items:
        if current_user.role == UserRole.CITIZEN and sos_owner_map.get(item.sos_id) != current_user.id:
            continue
        if current_user.role == UserRole.RESCUE_MEMBER and item.sos_id not in assigned_sos_for_leader:
            continue

        coords = sos_coord_map.get(item.sos_id)
        if coords is None:
            invalid_count += 1
            continue
        if cat_norm and cat_norm not in item.emergency_type.lower() and cat_norm not in (item.disaster_type or "").lower():
            continue
        if status_norm and item.status.value != status_norm:
            continue

        sos_markers.append(
            MapMarkerItem(
                id=str(item.sos_id),
                code=item.request_code,
                layer_type="sos",
                title=item.emergency_type,
                category=item.emergency_type,
                priority=item.priority_category.value,
                marker_color=PRIORITY_COLORS.get(item.priority_category.value, "#94a3b8"),
                status=item.status.value,
                latitude=coords[0],
                longitude=coords[1],
                timestamp=item.created_at,
                location_name=f"{item.location_name or ''}{', ' + item.city if item.city else ''}".strip(", "),
                details={
                    "priority_score": item.priority_score,
                    "people_count": item.people_count,
                    "medical_assistance_needed": item.medical_assistance_needed,
                    "trapped_indoors": item.trapped_indoors,
                    "used_fallback": item.ai_prediction.used_fallback,
                },
            )
        )

    # 3. Rescue Team Markers (hidden from CITIZEN accounts)
    team_markers: list[MapMarkerItem] = []
    if current_user.role in (UserRole.ADMIN, UserRole.OFFICER, UserRole.RESCUE_MEMBER):
        teams = db.scalars(select(RescueTeam).options(joinedload(RescueTeam.base_location))).unique().all()
        for team in teams:
            raw_lat = team.current_latitude if team.current_latitude is not None else (team.base_location.latitude if team.base_location else None)
            raw_lon = team.current_longitude if team.current_longitude is not None else (team.base_location.longitude if team.base_location else None)
            coords = _valid_coords(raw_lat, raw_lon)
            if coords is None:
                invalid_count += 1
                continue
            if cat_norm and cat_norm not in team.specialization.value.lower():
                continue
            if status_norm and team.status.value != status_norm:
                continue
            if q_norm and q_norm not in f"{team.team_code} {team.name} {team.specialization.value}".lower():
                continue

            team_markers.append(
                MapMarkerItem(
                    id=str(team.id),
                    code=team.team_code,
                    layer_type="team",
                    title=team.name,
                    category=team.specialization.value,
                    priority="TEAM",
                    marker_color="#38bdf8" if team.is_active else "#64748b",
                    status=team.status.value,
                    latitude=coords[0],
                    longitude=coords[1],
                    timestamp=team.location_updated_at or team.updated_at,
                    location_name=team.base_location.name if team.base_location else "Mobile Unit",
                    details={
                        "active_members_count": team.active_members_count,
                        "capacity": team.capacity,
                        "skills": team.skills,
                        "equipment": team.equipment,
                        "is_active": team.is_active,
                    },
                )
            )

    return GisMapDataResponse(
        disasters=disaster_markers,
        sos_requests=sos_markers,
        rescue_teams=team_markers,
        invalid_or_missing_coords_count=invalid_count,
        legend=PRIORITY_COLORS,
    )
