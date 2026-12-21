"""Real-database analytics aggregation service with CSV export (zero fabricated data)."""

from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import io

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AssignmentStatus,
    PriorityAssessment,
    PriorityCategory,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    SOSStatus,
    TeamStatus,
)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _load_filtered_sos_with_priority(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    category: str | None = None,
    priority: PriorityCategory | None = None,
    status_filter: SOSStatus | None = None,
) -> tuple[list[SOSRequest], dict[str, PriorityCategory]]:
    stmt = select(SOSRequest).options(joinedload(SOSRequest.rescue_assignments))
    rows = list(db.scalars(stmt.order_by(SOSRequest.created_at.asc())).unique().all())

    # Map latest priority assessment per SOS request from real DB records.
    assessments = db.scalars(
        select(PriorityAssessment).order_by(PriorityAssessment.created_at.asc())
    ).all()
    latest_priority: dict[str, PriorityCategory] = {}
    for assess in assessments:
        latest_priority[str(assess.sos_request_id)] = assess.priority_category

    start_utc = _as_utc(start_date)
    end_utc = _as_utc(end_date)
    cat_norm = category.strip().lower() if category and category.strip() else ""

    filtered: list[SOSRequest] = []
    for sos in rows:
        created_utc = _as_utc(sos.created_at)
        if start_utc and created_utc and created_utc < start_utc:
            continue
        if end_utc and created_utc and created_utc > end_utc:
            continue
        if cat_norm and cat_norm not in sos.emergency_type.lower():
            continue
        if status_filter and sos.status != status_filter:
            continue
        effective_priority = latest_priority.get(str(sos.id)) or PriorityCategory(sos.urgency.value)
        if priority and effective_priority != priority:
            continue
        filtered.append(sos)
    return filtered, latest_priority


def build_analytics_summary(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    category: str | None = None,
    priority: PriorityCategory | None = None,
    status_filter: SOSStatus | None = None,
) -> dict:
    """Compute operational KPIs and 6 chart series exclusively from real DB records."""
    sos_rows, latest_priority = _load_filtered_sos_with_priority(
        db,
        start_date=start_date,
        end_date=end_date,
        category=category,
        priority=priority,
        status_filter=status_filter,
    )
    teams = list(db.scalars(select(RescueTeam)).all())
    assignments = list(db.scalars(select(RescueAssignment)).all())
    sos_id_set = {str(s.id) for s in sos_rows}
    filtered_assignments = [a for a in assignments if str(a.sos_request_id) in sos_id_set]

    total_sos = len(sos_rows)
    pending_emergencies = sum(1 for s in sos_rows if s.status == SOSStatus.PENDING)

    priority_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    monthly_sos: dict[str, dict[str, int]] = defaultdict(lambda: {"reported": 0, "resolved": 0})
    monthly_completed_ops: Counter[str] = Counter()

    sos_created_map: dict[str, datetime] = {}
    for s in sos_rows:
        p_cat = (latest_priority.get(str(s.id)) or PriorityCategory(s.urgency.value)).value
        priority_counts[p_cat] += 1
        category_counts[s.emergency_type] += 1
        status_counts[s.status.value] += 1

        c_utc = _as_utc(s.created_at)
        if c_utc:
            sos_created_map[str(s.id)] = c_utc
            month_key = c_utc.strftime("%Y-%m")
            monthly_sos[month_key]["reported"] += 1
            if s.status in (SOSStatus.RESCUED, SOSStatus.CLOSED):
                monthly_sos[month_key]["resolved"] += 1

    response_minutes: list[float] = []
    completion_minutes: list[float] = []
    completed_ops = 0

    for a in filtered_assignments:
        disp_utc = _as_utc(a.dispatched_at)
        comp_utc = _as_utc(a.completed_at)
        sos_c = sos_created_map.get(str(a.sos_request_id))
        if disp_utc and sos_c:
            diff_min = max(0.0, (disp_utc - sos_c).total_seconds() / 60.0)
            response_minutes.append(diff_min)
        if a.status == AssignmentStatus.COMPLETED:
            completed_ops += 1
            if comp_utc:
                monthly_completed_ops[comp_utc.strftime("%Y-%m")] += 1
            if disp_utc and comp_utc:
                completion_minutes.append(max(0.0, (comp_utc - disp_utc).total_seconds() / 60.0))

    avg_response_min = round(sum(response_minutes) / len(response_minutes), 2) if response_minutes else None
    avg_completion_min = (
        round(sum(completion_minutes) / len(completion_minutes), 2) if completion_minutes else None
    )

    active_teams = [t for t in teams if t.is_active]
    available_teams = sum(1 for t in active_teams if t.status == TeamStatus.AVAILABLE)
    busy_teams = sum(1 for t in active_teams if t.status == TeamStatus.DEPLOYED)
    team_utilization_pct = (
        round((busy_teams / len(active_teams)) * 100.0, 1) if active_teams else 0.0
    )

    team_assignment_counts: Counter[str] = Counter(str(a.rescue_team_id) for a in filtered_assignments)
    team_utilization_chart = [
        {
            "label": f"{t.team_code} ({t.status.value})",
            "value": team_assignment_counts.get(str(t.id), 0),
            "meta": f"{t.active_members_count}/{t.capacity} staff",
        }
        for t in active_teams
    ]

    return {
        "kpis": {
            "total_sos_requests": total_sos,
            "pending_emergencies": pending_emergencies,
            "critical_emergencies": priority_counts.get("CRITICAL", 0),
            "high_priority_emergencies": priority_counts.get("HIGH", 0),
            "completed_rescue_operations": completed_ops,
            "average_response_time_minutes": avg_response_min,
            "average_rescue_completion_time_minutes": avg_completion_min,
            "available_rescue_teams": available_teams,
            "busy_rescue_teams": busy_teams,
            "team_utilization_percent": team_utilization_pct,
        },
        "charts": {
            "category_distribution": [
                {"label": k, "value": v} for k, v in category_counts.most_common()
            ],
            "priority_distribution": [
                {"label": level, "value": priority_counts.get(level, 0)}
                for level in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
            ],
            "monthly_sos_trends": [
                {"day": month, "reported": vals["reported"], "resolved": vals["resolved"]}
                for month, vals in sorted(monthly_sos.items())
            ],
            "rescue_completion_trends": [
                {"label": month, "value": count}
                for month, count in sorted(monthly_completed_ops.items())
            ],
            "team_utilization": team_utilization_chart,
            "status_distribution": [
                {"label": k, "value": v} for k, v in status_counts.most_common()
            ],
        },
        "metric_definitions": {
            "average_response_time_minutes": "Mean minutes elapsed from SOS creation to first rescue team dispatch.",
            "average_rescue_completion_time_minutes": "Mean minutes elapsed from team dispatch to COMPLETED mission report.",
            "team_utilization_percent": "Percentage of active rescue teams currently in DEPLOYED status.",
        },
    }


def export_analytics_csv(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    category: str | None = None,
    priority: PriorityCategory | None = None,
    status_filter: SOSStatus | None = None,
) -> str:
    """Export privacy-safe SOS analytics rows (no citizen email/phone) as CSV text."""
    sos_rows, latest_priority = _load_filtered_sos_with_priority(
        db,
        start_date=start_date,
        end_date=end_date,
        category=category,
        priority=priority,
        status_filter=status_filter,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "request_code",
            "emergency_type",
            "priority_category",
            "status",
            "people_count",
            "medical_assistance_needed",
            "trapped_indoors",
            "created_at_utc",
            "assignments_count",
        ]
    )
    for s in sos_rows:
        p_cat = (latest_priority.get(str(s.id)) or PriorityCategory(s.urgency.value)).value
        c_utc = _as_utc(s.created_at)
        writer.writerow(
            [
                s.request_code,
                s.emergency_type,
                p_cat,
                s.status.value,
                s.people_count,
                bool(s.medical_assistance_needed),
                bool(s.trapped_indoors),
                c_utc.isoformat() if c_utc else "",
                len(s.rescue_assignments),
            ]
        )
    return buf.getvalue()
