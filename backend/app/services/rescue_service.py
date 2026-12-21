import json
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import verify_mission_assignment
from app.models import (
    AssignmentStatus,
    DisasterEvent,
    Location,
    NotificationType,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    SOSStatus,
    StatusHistory,
    TeamSpecialization,
    TeamStatus,
    TrackedEntityType,
    User,
    UserRole,
    utc_now,
)
from app.schemas.rescue_assignment import (
    RescueAssignmentCancelRequest,
    RescueAssignmentCompleteRequest,
    RescueAssignmentCreate,
    RescueAssignmentProgressUpdate,
)
from app.schemas.rescue_team import (
    RescueTeamCreate,
    RescueTeamUpdate,
    TeamAvailabilityUpdateRequest,
    TeamLocationUpdateRequest,
)
from app.services.operations_helpers import (
    create_notification,
    generate_entity_code,
    publish_pending_notifications,
    record_status_history,
)

TERMINAL_ASSIGNMENT_STATUSES = frozenset(
    {AssignmentStatus.COMPLETED, AssignmentStatus.ABORTED, AssignmentStatus.CANCELLED}
)

ALLOWED_ASSIGNMENT_TRANSITIONS: dict[AssignmentStatus, frozenset[AssignmentStatus]] = {
    AssignmentStatus.PENDING: frozenset({AssignmentStatus.ASSIGNED, AssignmentStatus.CANCELLED}),
    AssignmentStatus.ASSIGNED: frozenset(
        {
            AssignmentStatus.ACCEPTED,
            AssignmentStatus.EN_ROUTE,
            AssignmentStatus.ON_SITE,
            AssignmentStatus.IN_PROGRESS,
            AssignmentStatus.COMPLETED,
            AssignmentStatus.CANCELLED,
            AssignmentStatus.ABORTED,
        }
    ),
    AssignmentStatus.ACCEPTED: frozenset(
        {
            AssignmentStatus.EN_ROUTE,
            AssignmentStatus.ON_SITE,
            AssignmentStatus.IN_PROGRESS,
            AssignmentStatus.COMPLETED,
            AssignmentStatus.CANCELLED,
            AssignmentStatus.ABORTED,
        }
    ),
    AssignmentStatus.EN_ROUTE: frozenset(
        {
            AssignmentStatus.ON_SITE,
            AssignmentStatus.IN_PROGRESS,
            AssignmentStatus.COMPLETED,
            AssignmentStatus.CANCELLED,
            AssignmentStatus.ABORTED,
        }
    ),
    AssignmentStatus.ON_SITE: frozenset(
        {
            AssignmentStatus.IN_PROGRESS,
            AssignmentStatus.COMPLETED,
            AssignmentStatus.CANCELLED,
            AssignmentStatus.ABORTED,
        }
    ),
    AssignmentStatus.IN_PROGRESS: frozenset(
        {
            AssignmentStatus.COMPLETED,
            AssignmentStatus.CANCELLED,
            AssignmentStatus.ABORTED,
        }
    ),
    AssignmentStatus.COMPLETED: frozenset(),
    AssignmentStatus.ABORTED: frozenset(),
    AssignmentStatus.CANCELLED: frozenset(),
}


def _validate_team_references(
    db: Session,
    *,
    leader_id: uuid.UUID | None,
    base_location_id: uuid.UUID | None,
) -> None:
    if leader_id is not None:
        leader = db.get(User, leader_id)
        if leader is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assigned team leader user was not found",
            )
        if not leader.is_active or leader.role != UserRole.RESCUE_MEMBER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Team leader must be an active RESCUE_MEMBER account",
            )

    if base_location_id is not None and db.get(Location, base_location_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Base location was not found",
        )


def create_rescue_team(
    db: Session,
    *,
    current_user: User,
    payload: RescueTeamCreate,
) -> RescueTeam:
    """Create a rescue team unit (Officer/Admin only)."""
    normalized_code = payload.team_code.strip().upper()
    normalized_name = payload.name.strip()

    if db.scalar(select(RescueTeam.id).where(RescueTeam.team_code == normalized_code)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Rescue team code '{normalized_code}' already exists",
        )
    if db.scalar(select(RescueTeam.id).where(RescueTeam.name == normalized_name)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Rescue team name '{normalized_name}' already exists",
        )

    _validate_team_references(
        db,
        leader_id=payload.leader_id,
        base_location_id=payload.base_location_id,
    )

    team = RescueTeam(
        team_code=normalized_code,
        name=normalized_name,
        specialization=payload.specialization,
        status=payload.status,
        leader_id=payload.leader_id,
        base_location_id=payload.base_location_id,
        capacity=payload.capacity,
        active_members_count=payload.active_members_count,
        vehicle_type=payload.vehicle_type,
        contact_radio_channel=payload.contact_radio_channel,
        contact_phone=payload.contact_phone,
        skills_json=json.dumps(payload.skills),
        equipment_json=json.dumps(payload.equipment),
        current_latitude=payload.current_latitude,
        current_longitude=payload.current_longitude,
        location_updated_at=utc_now() if payload.current_latitude is not None else None,
        is_active=True,
    )
    db.add(team)
    db.flush()

    record_status_history(
        db,
        entity_type=TrackedEntityType.RESCUE_TEAM,
        entity_id=team.id,
        changed_by_id=current_user.id,
        previous_status=None,
        new_status=team.status.value,
        change_reason="Rescue team unit registered",
    )
    db.commit()
    return get_rescue_team(db, team_id=team.id)


def list_rescue_teams(
    db: Session,
    *,
    current_user: User,
    status_filter: TeamStatus | None = None,
    specialization_filter: TeamSpecialization | None = None,
    mine_only: bool = False,
) -> list[RescueTeam]:
    """List rescue teams filtered by status, specialization, or leader ownership."""
    stmt = select(RescueTeam).options(joinedload(RescueTeam.base_location))

    if current_user.role == UserRole.RESCUE_MEMBER and mine_only:
        stmt = stmt.where(RescueTeam.leader_id == current_user.id)
    if status_filter is not None:
        stmt = stmt.where(RescueTeam.status == status_filter)
    if specialization_filter is not None:
        stmt = stmt.where(RescueTeam.specialization == specialization_filter)

    return list(db.scalars(stmt.order_by(RescueTeam.created_at.desc())).all())


def get_rescue_team(db: Session, *, team_id: uuid.UUID) -> RescueTeam:
    """Return a single rescue team with its staging location."""
    stmt = (
        select(RescueTeam)
        .where(RescueTeam.id == team_id)
        .options(joinedload(RescueTeam.base_location))
    )
    team = db.scalars(stmt).unique().one_or_none()
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue team not found",
        )
    return team


def update_rescue_team(
    db: Session,
    *,
    team_id: uuid.UUID,
    current_user: User,
    payload: RescueTeamUpdate,
) -> RescueTeam:
    """Update rescue team attributes, capacity, or operational readiness."""
    team = db.get(RescueTeam, team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue team not found",
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"reason"})
    if "leader_id" in updates or "base_location_id" in updates:
        _validate_team_references(
            db,
            leader_id=updates.get("leader_id"),
            base_location_id=updates.get("base_location_id"),
        )

    new_capacity = updates.get("capacity", team.capacity)
    new_members = updates.get("active_members_count", team.active_members_count)
    if new_members > new_capacity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="active_members_count cannot exceed team capacity",
        )

    if "name" in updates:
        cleaned_name = updates["name"].strip()
        duplicate = db.scalar(
            select(RescueTeam.id).where(RescueTeam.name == cleaned_name, RescueTeam.id != team.id)
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Rescue team name '{cleaned_name}' already exists",
            )
        updates["name"] = cleaned_name

    previous_status = team.status.value
    previous_active = team.is_active
    if "skills" in updates:
        skills_list = updates.pop("skills")
        team.skills_json = json.dumps(skills_list if skills_list is not None else [])
    if "equipment" in updates:
        equipment_list = updates.pop("equipment")
        team.equipment_json = json.dumps(equipment_list if equipment_list is not None else [])

    for field_name, value in updates.items():
        setattr(team, field_name, value)

    if "status" in updates and updates["status"].value != previous_status:
        record_status_history(
            db,
            entity_type=TrackedEntityType.RESCUE_TEAM,
            entity_id=team.id,
            changed_by_id=current_user.id,
            previous_status=previous_status,
            new_status=team.status.value,
            change_reason=payload.reason or f"Team status updated to {team.status.value}",
        )
    elif "is_active" in updates and updates["is_active"] != previous_active:
        record_status_history(
            db,
            entity_type=TrackedEntityType.RESCUE_TEAM,
            entity_id=team.id,
            changed_by_id=current_user.id,
            previous_status="ACTIVE" if previous_active else "INACTIVE",
            new_status="ACTIVE" if team.is_active else "INACTIVE",
            change_reason=payload.reason or (
                "Team reactivated" if team.is_active else "Team deactivated"
            ),
        )

    db.commit()
    return get_rescue_team(db, team_id=team.id)


def list_team_leaders(db: Session) -> list[User]:
    """Return active RESCUE_MEMBER accounts eligible to lead rescue teams."""
    stmt = (
        select(User)
        .where(User.role == UserRole.RESCUE_MEMBER, User.is_active.is_(True))
        .order_by(User.full_name.asc())
    )
    return list(db.scalars(stmt).all())


def _verify_team_manage_or_leader(team: RescueTeam, current_user: User) -> None:
    if current_user.role in (UserRole.OFFICER, UserRole.ADMIN):
        return
    if current_user.role == UserRole.RESCUE_MEMBER and team.leader_id == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Only an OFFICER, ADMIN, or the assigned team leader may perform this action",
    )


def update_team_location(
    db: Session,
    *,
    team_id: uuid.UUID,
    current_user: User,
    payload: TeamLocationUpdateRequest,
) -> RescueTeam:
    """Update live GPS coordinates for a rescue team."""
    team = db.get(RescueTeam, team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue team not found",
        )
    _verify_team_manage_or_leader(team, current_user)
    team.current_latitude = payload.latitude
    team.current_longitude = payload.longitude
    team.location_updated_at = utc_now()
    db.commit()
    return get_rescue_team(db, team_id=team.id)


def update_team_availability(
    db: Session,
    *,
    team_id: uuid.UUID,
    current_user: User,
    payload: TeamAvailabilityUpdateRequest,
) -> RescueTeam:
    """Update operational availability status for a rescue team with audit logging."""
    team = db.get(RescueTeam, team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue team not found",
        )
    _verify_team_manage_or_leader(team, current_user)

    if team.status != payload.status:
        prev_status = team.status.value
        team.status = payload.status
        record_status_history(
            db,
            entity_type=TrackedEntityType.RESCUE_TEAM,
            entity_id=team.id,
            changed_by_id=current_user.id,
            previous_status=prev_status,
            new_status=payload.status.value,
            change_reason=payload.reason or f"Availability updated to {payload.status.value}",
        )
        db.commit()
    return get_rescue_team(db, team_id=team.id)


def get_team_history(
    db: Session,
    *,
    team_id: uuid.UUID,
    current_user: User,
) -> dict:
    """Return assignment and status audit history for a rescue team."""
    team = db.get(RescueTeam, team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue team not found",
        )
    _verify_team_manage_or_leader(team, current_user)

    assignments = list(
        db.scalars(
            select(RescueAssignment)
            .where(RescueAssignment.rescue_team_id == team.id)
            .order_by(RescueAssignment.dispatched_at.desc())
        ).all()
    )
    history = list(
        db.scalars(
            select(StatusHistory)
            .where(
                StatusHistory.entity_type == TrackedEntityType.RESCUE_TEAM,
                StatusHistory.rescue_team_id == team.id,
            )
            .order_by(StatusHistory.created_at.desc())
        ).all()
    )
    return {
        "team_id": team.id,
        "team_code": team.team_code,
        "assignments": assignments,
        "status_history": history,
    }


def _load_assignment_with_details(db: Session, assignment_id: uuid.UUID) -> RescueAssignment | None:
    stmt = (
        select(RescueAssignment)
        .where(RescueAssignment.id == assignment_id)
        .options(
            joinedload(RescueAssignment.sos_request).joinedload(SOSRequest.location),
            joinedload(RescueAssignment.rescue_team).joinedload(RescueTeam.base_location),
            joinedload(RescueAssignment.status_history),
        )
    )
    return db.scalars(stmt).unique().one_or_none()


def create_rescue_assignment(
    db: Session,
    *,
    dispatcher: User,
    payload: RescueAssignmentCreate,
) -> RescueAssignment:
    """Dispatch a rescue team to an SOS request (Officer/Admin only)."""
    sos = db.get(SOSRequest, payload.sos_request_id)
    if sos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target SOS request was not found",
        )
    if sos.status in (SOSStatus.RESCUED, SOSStatus.CLOSED, SOSStatus.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot dispatch a team to SOS request in '{sos.status.value}' state",
        )

    team = db.get(RescueTeam, payload.rescue_team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target rescue team was not found",
        )

    existing_pair = db.scalar(
        select(RescueAssignment.id).where(
            RescueAssignment.sos_request_id == sos.id,
            RescueAssignment.rescue_team_id == team.id,
        )
    )
    if existing_pair is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This rescue team is already assigned to the specified SOS request",
        )

    if not team.is_active or team.status in (
        TeamStatus.DEPLOYED,
        TeamStatus.OFF_DUTY,
        TeamStatus.MAINTENANCE,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rescue team '{team.team_code}' is unavailable ({team.status.value})",
        )

    disaster_event_id = payload.disaster_event_id or sos.disaster_event_id
    if disaster_event_id is not None and db.get(DisasterEvent, disaster_event_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced disaster event was not found",
        )

    assignment = RescueAssignment(
        assignment_code=generate_entity_code("MIS"),
        sos_request_id=sos.id,
        rescue_team_id=team.id,
        disaster_event_id=disaster_event_id,
        assigned_by_id=dispatcher.id,
        status=AssignmentStatus.ASSIGNED,
        priority_rank=payload.priority_rank,
        instructions=payload.instructions,
        people_rescued=0,
        dispatched_at=utc_now(),
    )
    db.add(assignment)
    db.flush()

    record_status_history(
        db,
        entity_type=TrackedEntityType.RESCUE_ASSIGNMENT,
        entity_id=assignment.id,
        changed_by_id=dispatcher.id,
        previous_status=None,
        new_status=AssignmentStatus.ASSIGNED.value,
        change_reason=f"Team {team.team_code} dispatched to {sos.request_code}",
    )

    if sos.status in (SOSStatus.PENDING, SOSStatus.TRIAGED):
        prev_sos_status = sos.status.value
        sos.status = SOSStatus.DISPATCHED
        record_status_history(
            db,
            entity_type=TrackedEntityType.SOS_REQUEST,
            entity_id=sos.id,
            changed_by_id=dispatcher.id,
            previous_status=prev_sos_status,
            new_status=SOSStatus.DISPATCHED.value,
            change_reason=f"Assigned mission {assignment.assignment_code}",
        )

    if team.status == TeamStatus.AVAILABLE:
        team.status = TeamStatus.DEPLOYED
        record_status_history(
            db,
            entity_type=TrackedEntityType.RESCUE_TEAM,
            entity_id=team.id,
            changed_by_id=dispatcher.id,
            previous_status=TeamStatus.AVAILABLE.value,
            new_status=TeamStatus.DEPLOYED.value,
            change_reason=f"Deployed on mission {assignment.assignment_code}",
        )

    if team.leader_id:
        create_notification(
            db,
            user_id=team.leader_id,
            notification_type=NotificationType.ASSIGNMENT_UPDATE,
            title=f"Mission Assigned: {assignment.assignment_code}",
            message=f"{team.name} dispatched to {sos.request_code} ({sos.emergency_type}).",
            disaster_event_id=disaster_event_id,
            sos_request_id=sos.id,
            rescue_assignment_id=assignment.id,
        )
    create_notification(
        db,
        user_id=sos.requester_id,
        notification_type=NotificationType.ASSIGNMENT_UPDATE,
        title=f"Rescue Team Dispatched: {sos.request_code}",
        message=f"{team.name} has been assigned to respond to your SOS request.",
        disaster_event_id=disaster_event_id,
        sos_request_id=sos.id,
        rescue_assignment_id=assignment.id,
    )

    db.commit()
    publish_pending_notifications(db)
    return get_rescue_assignment(db, assignment_id=assignment.id, current_user=dispatcher)


def list_rescue_assignments(
    db: Session,
    *,
    current_user: User,
    status_filter: AssignmentStatus | None = None,
    team_id: uuid.UUID | None = None,
    sos_request_id: uuid.UUID | None = None,
) -> list[RescueAssignment]:
    """List assignments for Officers/Admins or scoped strictly to a Rescue Member's led teams."""
    stmt = select(RescueAssignment).options(
        joinedload(RescueAssignment.sos_request).joinedload(SOSRequest.location),
        joinedload(RescueAssignment.rescue_team).joinedload(RescueTeam.base_location),
    )

    if current_user.role == UserRole.RESCUE_MEMBER:
        stmt = stmt.join(RescueAssignment.rescue_team).where(RescueTeam.leader_id == current_user.id)
    elif current_user.role not in (UserRole.OFFICER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient role permissions to view rescue missions",
        )

    if status_filter is not None:
        stmt = stmt.where(RescueAssignment.status == status_filter)
    if team_id is not None:
        stmt = stmt.where(RescueAssignment.rescue_team_id == team_id)
    if sos_request_id is not None:
        stmt = stmt.where(RescueAssignment.sos_request_id == sos_request_id)

    return list(
        db.scalars(
            stmt.order_by(RescueAssignment.priority_rank.asc(), RescueAssignment.dispatched_at.desc())
        ).all()
    )


def get_rescue_assignment(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
) -> RescueAssignment:
    """Return a single rescue assignment after verifying horizontal mission ownership."""
    assignment = _load_assignment_with_details(db, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue assignment not found",
        )

    assigned_members = (
        [assignment.rescue_team.leader_id]
        if assignment.rescue_team and assignment.rescue_team.leader_id is not None
        else []
    )
    verify_mission_assignment(
        current_user,
        assigned_members,
        allow_roles=(UserRole.OFFICER, UserRole.ADMIN),
    )

    assignment.status_history.sort(key=lambda item: item.created_at)
    return assignment


def _apply_mission_status_update(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
    new_status: AssignmentStatus,
    people_rescued: int | None,
    notes: str | None,
) -> RescueAssignment:
    assignment = _load_assignment_with_details(db, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue assignment not found",
        )

    assigned_members = (
        [assignment.rescue_team.leader_id]
        if assignment.rescue_team and assignment.rescue_team.leader_id is not None
        else []
    )
    verify_mission_assignment(
        current_user,
        assigned_members,
        allow_roles=(UserRole.OFFICER, UserRole.ADMIN),
    )

    if assignment.status in TERMINAL_ASSIGNMENT_STATUSES and new_status != assignment.status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition mission after it is already {assignment.status.value}",
        )

    if new_status != assignment.status:
        allowed_next = ALLOWED_ASSIGNMENT_TRANSITIONS.get(assignment.status, frozenset())
        if new_status not in allowed_next:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid mission transition from {assignment.status.value} to {new_status.value}",
            )

    cleaned_notes = notes.strip() if notes else None
    if new_status == AssignmentStatus.CANCELLED and (not cleaned_notes or len(cleaned_notes) < 5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A cancellation reason of at least 5 characters is required",
        )

    now = utc_now()
    previous_status = assignment.status.value
    assignment.status = new_status
    if people_rescued is not None:
        assignment.people_rescued = people_rescued

    if new_status == AssignmentStatus.ACCEPTED and assignment.accepted_at is None:
        assignment.accepted_at = now
        assignment.accepted_by_id = current_user.id

    if new_status in (AssignmentStatus.ON_SITE, AssignmentStatus.IN_PROGRESS) and assignment.arrived_at is None:
        assignment.arrived_at = now

    if new_status == AssignmentStatus.CANCELLED:
        assignment.cancelled_at = assignment.cancelled_at or now
        assignment.cancelled_by_id = current_user.id
        assignment.cancellation_reason = cleaned_notes
        assignment.completed_at = assignment.completed_at or now
    elif new_status in TERMINAL_ASSIGNMENT_STATUSES:
        assignment.completed_at = assignment.completed_at or now
        if cleaned_notes:
            assignment.completion_notes = cleaned_notes
    else:
        assignment.completed_at = None

    record_status_history(
        db,
        entity_type=TrackedEntityType.RESCUE_ASSIGNMENT,
        entity_id=assignment.id,
        changed_by_id=current_user.id,
        previous_status=previous_status,
        new_status=new_status.value,
        change_reason=cleaned_notes or f"Mission progressed to {new_status.value}",
    )

    sos = assignment.sos_request
    team = assignment.rescue_team

    if sos is not None:
        if new_status in (AssignmentStatus.ON_SITE, AssignmentStatus.IN_PROGRESS) and sos.status == SOSStatus.DISPATCHED:
            sos.status = SOSStatus.IN_PROGRESS
            record_status_history(
                db,
                entity_type=TrackedEntityType.SOS_REQUEST,
                entity_id=sos.id,
                changed_by_id=current_user.id,
                previous_status=SOSStatus.DISPATCHED.value,
                new_status=SOSStatus.IN_PROGRESS.value,
                change_reason=f"Mission {assignment.assignment_code} active on site",
            )
        elif new_status == AssignmentStatus.COMPLETED and sos.status != SOSStatus.RESCUED:
            prev_sos = sos.status.value
            sos.status = SOSStatus.RESCUED
            sos.resolved_at = now
            record_status_history(
                db,
                entity_type=TrackedEntityType.SOS_REQUEST,
                entity_id=sos.id,
                changed_by_id=current_user.id,
                previous_status=prev_sos,
                new_status=SOSStatus.RESCUED.value,
                change_reason=f"Completed by mission {assignment.assignment_code}",
            )
        elif new_status == AssignmentStatus.CANCELLED and sos.status in (
            SOSStatus.DISPATCHED,
            SOSStatus.IN_PROGRESS,
        ):
            other_sos_active = db.scalar(
                select(func.count(RescueAssignment.id)).where(
                    RescueAssignment.sos_request_id == sos.id,
                    RescueAssignment.id != assignment.id,
                    RescueAssignment.status.notin_(list(TERMINAL_ASSIGNMENT_STATUSES)),
                )
            )
            if not other_sos_active:
                prev_sos = sos.status.value
                sos.status = SOSStatus.TRIAGED
                record_status_history(
                    db,
                    entity_type=TrackedEntityType.SOS_REQUEST,
                    entity_id=sos.id,
                    changed_by_id=current_user.id,
                    previous_status=prev_sos,
                    new_status=SOSStatus.TRIAGED.value,
                    change_reason=f"Mission {assignment.assignment_code} cancelled; returned for reassignment",
                )

    if new_status in TERMINAL_ASSIGNMENT_STATUSES and team is not None:
        other_active = db.scalar(
            select(func.count(RescueAssignment.id)).where(
                RescueAssignment.rescue_team_id == team.id,
                RescueAssignment.id != assignment.id,
                RescueAssignment.status.notin_(list(TERMINAL_ASSIGNMENT_STATUSES)),
            )
        )
        if not other_active and team.status == TeamStatus.DEPLOYED:
            team.status = TeamStatus.AVAILABLE
            record_status_history(
                db,
                entity_type=TrackedEntityType.RESCUE_TEAM,
                entity_id=team.id,
                changed_by_id=current_user.id,
                previous_status=TeamStatus.DEPLOYED.value,
                new_status=TeamStatus.AVAILABLE.value,
                change_reason=f"Returned to available pool after {assignment.assignment_code}",
            )

    if new_status == AssignmentStatus.ACCEPTED and assignment.assigned_by_id and assignment.assigned_by_id != current_user.id:
        create_notification(
            db,
            user_id=assignment.assigned_by_id,
            notification_type=NotificationType.ASSIGNMENT_UPDATE,
            title=f"Mission Accepted: {assignment.assignment_code}",
            message=f"{team.name if team else 'Rescue team'} accepted mission {assignment.assignment_code}.",
            disaster_event_id=assignment.disaster_event_id,
            sos_request_id=sos.id if sos else None,
            rescue_assignment_id=assignment.id,
        )
    elif new_status == AssignmentStatus.CANCELLED and sos is not None:
        if team and team.leader_id and team.leader_id != current_user.id:
            create_notification(
                db,
                user_id=team.leader_id,
                notification_type=NotificationType.ASSIGNMENT_UPDATE,
                title=f"Mission Cancelled: {assignment.assignment_code}",
                message=f"Reason: {cleaned_notes}",
                disaster_event_id=assignment.disaster_event_id,
                sos_request_id=sos.id,
                rescue_assignment_id=assignment.id,
            )
    elif new_status == AssignmentStatus.COMPLETED and sos is not None:
        create_notification(
            db,
            user_id=sos.requester_id,
            notification_type=NotificationType.RESCUE_COMPLETED,
            title=f"Rescue Completed: {sos.request_code}",
            message=f"Mission {assignment.assignment_code} completed ({assignment.people_rescued} rescued).",
            disaster_event_id=assignment.disaster_event_id,
            sos_request_id=sos.id,
            rescue_assignment_id=assignment.id,
        )
        if assignment.assigned_by_id and assignment.assigned_by_id != current_user.id:
            create_notification(
                db,
                user_id=assignment.assigned_by_id,
                notification_type=NotificationType.RESCUE_COMPLETED,
                title=f"Completion Report: {assignment.assignment_code}",
                message=cleaned_notes or f"Mission {assignment.assignment_code} completed cleanly.",
                disaster_event_id=assignment.disaster_event_id,
                sos_request_id=sos.id,
                rescue_assignment_id=assignment.id,
            )

    if new_status in (AssignmentStatus.ON_SITE, AssignmentStatus.IN_PROGRESS) and sos is not None:
        create_notification(
            db,
            user_id=sos.requester_id,
            notification_type=NotificationType.ASSIGNMENT_UPDATE,
            title=f"Rescue Operation {new_status.value}: {sos.request_code}",
            message=f"Mission {assignment.assignment_code} is now {new_status.value}.",
            disaster_event_id=assignment.disaster_event_id,
            sos_request_id=sos.id,
            rescue_assignment_id=assignment.id,
        )
        if assignment.assigned_by_id and assignment.assigned_by_id != current_user.id:
            create_notification(
                db,
                user_id=assignment.assigned_by_id,
                notification_type=NotificationType.ASSIGNMENT_UPDATE,
                title=f"Mission {new_status.value}: {assignment.assignment_code}",
                message=cleaned_notes or f"Mission progressed to {new_status.value}.",
                disaster_event_id=assignment.disaster_event_id,
                sos_request_id=sos.id,
                rescue_assignment_id=assignment.id,
            )

    db.commit()
    publish_pending_notifications(db)
    return get_rescue_assignment(db, assignment_id=assignment.id, current_user=current_user)


def update_assignment_progress(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
    payload: RescueAssignmentProgressUpdate,
) -> RescueAssignment:
    """Advance mission status (EN_ROUTE, ON_SITE, IN_PROGRESS, etc.)."""
    return _apply_mission_status_update(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        new_status=payload.status,
        people_rescued=payload.people_rescued,
        notes=payload.notes,
    )


def accept_rescue_assignment(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
    notes: str | None = None,
) -> RescueAssignment:
    """Confirm acceptance of an assigned rescue mission."""
    return _apply_mission_status_update(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        new_status=AssignmentStatus.ACCEPTED,
        people_rescued=None,
        notes=notes or "Assignment accepted by rescue team",
    )


def cancel_rescue_assignment(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
    payload: RescueAssignmentCancelRequest,
) -> RescueAssignment:
    """Cancel an active mission with a mandatory reason and release the team if idle."""
    return _apply_mission_status_update(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        new_status=AssignmentStatus.CANCELLED,
        people_rescued=None,
        notes=payload.reason,
    )


def get_assignment_history(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
) -> list[StatusHistory]:
    """Return ordered audit trail for a rescue assignment after authorization check."""
    assignment = get_rescue_assignment(db, assignment_id=assignment_id, current_user=current_user)
    return list(assignment.status_history)


def complete_rescue_assignment(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    current_user: User,
    payload: RescueAssignmentCompleteRequest,
) -> RescueAssignment:
    """Submit final completion or abort report for an assigned mission."""
    if payload.status not in TERMINAL_ASSIGNMENT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Completion report status must be COMPLETED or ABORTED",
        )
    return _apply_mission_status_update(
        db,
        assignment_id=assignment_id,
        current_user=current_user,
        new_status=payload.status,
        people_rescued=payload.people_rescued,
        notes=payload.completion_notes,
    )
