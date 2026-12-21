"""Advisory intelligent rescue team recommendation engine (never auto-assigns)."""

import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AssignmentStatus,
    DisasterType,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    TeamSpecialization,
    TeamStatus,
    User,
)
from app.schemas.rescue_team import TeamRecommendationItem, TeamRecommendationResponse
from app.services.priority_service import get_sos_priority_detail

TERMINAL_STATUSES = (
    AssignmentStatus.COMPLETED,
    AssignmentStatus.ABORTED,
    AssignmentStatus.CANCELLED,
)

# Maps hazard types and emergency keywords to primary/secondary team specializations.
HAZARD_SPECIALIZATION_PREF: dict[DisasterType, set[TeamSpecialization]] = {
    DisasterType.FLOOD: {TeamSpecialization.WATER_RESCUE, TeamSpecialization.SEARCH_AND_RESCUE},
    DisasterType.CYCLONE: {TeamSpecialization.WATER_RESCUE, TeamSpecialization.SEARCH_AND_RESCUE, TeamSpecialization.AIR_SUPPORT},
    DisasterType.EARTHQUAKE: {TeamSpecialization.SEARCH_AND_RESCUE, TeamSpecialization.MEDICAL},
    DisasterType.LANDSLIDE: {TeamSpecialization.SEARCH_AND_RESCUE, TeamSpecialization.MEDICAL},
    DisasterType.FIRE: {TeamSpecialization.FIRE_SUPPRESSION, TeamSpecialization.MEDICAL},
    DisasterType.INDUSTRIAL: {TeamSpecialization.FIRE_SUPPRESSION, TeamSpecialization.MEDICAL},
    DisasterType.MEDICAL_EMERGENCY: {TeamSpecialization.MEDICAL},
    DisasterType.OTHER: {TeamSpecialization.SEARCH_AND_RESCUE, TeamSpecialization.LOGISTICS},
}

EQUIPMENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "water": ("boat", "raft", "water", "lifejacket", "pump", "zodiac", "dive"),
    "medical": ("medical", "oxygen", "defibrillator", "ambulance", "triage", "first aid", "insulin"),
    "collapse": ("hydraulic", "cutter", "spreader", "thermal", "shoring", "k9", "search"),
    "fire": ("extinguisher", "foam", "hose", "thermal", "breathing", "ladder", "fire"),
    "air": ("helicopter", "drone", "winch", "air"),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(r * c, 2)


def _infer_equipment_needs(sos: SOSRequest) -> set[str]:
    text = f"{sos.emergency_type} {sos.description}".lower()
    needs: set[str] = set()
    if sos.medical_assistance_needed or any(k in text for k in ("medical", "cardiac", "oxygen", "bleeding", "insulin")):
        needs.add("medical")
    if any(k in text for k in ("flood", "water", "rooftop", "boat", "drown")):
        needs.add("water")
    if sos.trapped_indoors or any(k in text for k in ("collapse", "trapped", "debris", "rubble")):
        needs.add("collapse")
    if any(k in text for k in ("fire", "smoke", "burn", "chemical", "gas")):
        needs.add("fire")
    return needs


def recommend_teams_for_sos(
    db: Session,
    *,
    sos_id: uuid.UUID,
    officer_user: User,
) -> TeamRecommendationResponse:
    """Score and rank rescue teams for an SOS request; officer approval is always required."""
    sos_stmt = (
        select(SOSRequest)
        .where(SOSRequest.id == sos_id)
        .options(
            joinedload(SOSRequest.location),
            joinedload(SOSRequest.disaster_event),
            joinedload(SOSRequest.rescue_assignments),
        )
    )
    sos = db.scalars(sos_stmt).unique().one_or_none()
    if sos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOS request not found",
        )

    priority_detail = get_sos_priority_detail(db, sos_id=sos_id, current_user=officer_user)
    teams = db.scalars(select(RescueTeam).options(joinedload(RescueTeam.base_location))).unique().all()

    active_counts_rows = db.execute(
        select(RescueAssignment.rescue_team_id, func.count(RescueAssignment.id))
        .where(RescueAssignment.status.notin_(TERMINAL_STATUSES))
        .group_by(RescueAssignment.rescue_team_id)
    ).all()
    active_counts = {tid: int(cnt) for tid, cnt in active_counts_rows}
    already_assigned_ids = {a.rescue_team_id for a in sos.rescue_assignments}

    sos_lat = float(sos.location.latitude) if sos.location and sos.location.latitude is not None else None
    sos_lon = float(sos.location.longitude) if sos.location and sos.location.longitude is not None else None
    valid_sos_coords = sos_lat is not None and sos_lon is not None and -90 <= sos_lat <= 90 and -180 <= sos_lon <= 180

    disaster_type = sos.disaster_event.disaster_type if sos.disaster_event else None
    preferred_specs = set(HAZARD_SPECIALIZATION_PREF.get(disaster_type, set())) if disaster_type else set()
    equip_needs = _infer_equipment_needs(sos)
    if "medical" in equip_needs:
        preferred_specs.add(TeamSpecialization.MEDICAL)
    if "water" in equip_needs:
        preferred_specs.add(TeamSpecialization.WATER_RESCUE)
    if "fire" in equip_needs:
        preferred_specs.add(TeamSpecialization.FIRE_SUPPRESSION)
    if "collapse" in equip_needs:
        preferred_specs.add(TeamSpecialization.SEARCH_AND_RESCUE)

    ranked: list[TeamRecommendationItem] = []

    for team in teams:
        reasons: list[str] = []
        score = 0
        already_assigned = team.id in already_assigned_ids
        active_count = active_counts.get(team.id, 0)

        # 1. Availability & Eligibility (0..30)
        is_eligible = True
        if already_assigned:
            is_eligible = False
            reasons.append("Already assigned to this SOS request (duplicate blocked)")
        elif not team.is_active:
            is_eligible = False
            reasons.append("Team is deactivated")
        elif team.status == TeamStatus.AVAILABLE:
            score += 30
            reasons.append("Team is AVAILABLE for immediate dispatch (+30)")
        else:
            is_eligible = False
            reasons.append(f"Team currently unavailable ({team.status.value})")

        # 2. Skills & Specialization Match (0..25)
        skills_text = " ".join(team.skills).lower()
        if team.specialization in preferred_specs:
            score += 22
            reasons.append(f"Specialization {team.specialization.value} matches emergency (+22)")
        elif team.specialization == TeamSpecialization.SEARCH_AND_RESCUE:
            score += 12
            reasons.append("General SEARCH_AND_RESCUE capability (+12)")
        else:
            score += 4
            reasons.append(f"Cross-support specialization {team.specialization.value} (+4)")

        if any(need in skills_text for need in equip_needs):
            score += 3
            reasons.append("Listed team skills match emergency requirements (+3)")

        # 3. Equipment Match (0..15)
        equip_text = f"{' '.join(team.equipment)} {team.vehicle_type or ''}".lower()
        if equip_needs:
            matched_needs = [
                need for need in equip_needs if any(kw in equip_text for kw in EQUIPMENT_KEYWORDS[need])
            ]
            if matched_needs:
                eq_pts = min(15, round(15 * (len(matched_needs) / len(equip_needs))))
                score += eq_pts
                reasons.append(f"Equipment covers {', '.join(sorted(matched_needs))} (+{eq_pts})")
            else:
                reasons.append("No direct equipment tag match recorded (+0)")
        else:
            score += 8
            reasons.append("No specialized equipment flagged as required (+8)")

        # 4. Haversine Distance (0..20)
        t_lat = (
            float(team.current_latitude)
            if team.current_latitude is not None
            else (float(team.base_location.latitude) if team.base_location else None)
        )
        t_lon = (
            float(team.current_longitude)
            if team.current_longitude is not None
            else (float(team.base_location.longitude) if team.base_location else None)
        )
        distance_km: float | None = None
        if valid_sos_coords and t_lat is not None and t_lon is not None and -90 <= t_lat <= 90 and -180 <= t_lon <= 180:
            distance_km = haversine_km(sos_lat, sos_lon, t_lat, t_lon)
            if distance_km <= 5:
                d_pts = 20
            elif distance_km <= 15:
                d_pts = 15
            elif distance_km <= 40:
                d_pts = 10
            elif distance_km <= 100:
                d_pts = 5
            else:
                d_pts = 2
            score += d_pts
            reasons.append(f"Distance to SOS: {distance_km:.2f} km (+{d_pts})")
        else:
            score += 5
            reasons.append("GPS distance unavailable (missing team or SOS coordinates; +5 neutral)")

        # 5. Capacity & Active Workload (0..10)
        if team.active_members_count >= min(sos.people_count, 4):
            score += 6
            reasons.append(f"Adequate staffing ({team.active_members_count}/{team.capacity} active; +6)")
        else:
            score += 2
            reasons.append(f"Limited active staff ({team.active_members_count}/{team.capacity}; +2)")

        if active_count == 0:
            score += 4
            reasons.append("No active concurrent missions (+4)")
        else:
            reasons.append(f"{active_count} active mission(s) already assigned (+0)")

        ranked.append(
            TeamRecommendationItem(
                team_id=team.id,
                team_code=team.team_code,
                name=team.name,
                specialization=team.specialization,
                status=team.status,
                is_active=team.is_active,
                capacity=team.capacity,
                active_members_count=team.active_members_count,
                active_assignments_count=active_count,
                distance_km=distance_km,
                suitability_score=max(0, min(100, int(score))),
                is_eligible=is_eligible,
                already_assigned=already_assigned,
                reasons=reasons,
            )
        )

    ranked.sort(
        key=lambda item: (
            0 if item.is_eligible else 1,
            -item.suitability_score,
            item.distance_km if item.distance_km is not None else float("inf"),
        )
    )

    return TeamRecommendationResponse(
        sos_id=sos.id,
        request_code=sos.request_code,
        emergency_type=sos.emergency_type,
        priority_category=priority_detail.priority_category.value,
        priority_score=priority_detail.priority_score,
        requires_officer_approval=True,
        recommendations=ranked,
    )
