"""Deterministic FIFO vs AI-Assisted Explainable Prioritization benchmark."""

from pathlib import Path

from app.intelligence.ml.train_evaluate import DEFAULT_MODELS_DIR
from app.models.disaster_event import DisasterType, SeverityLevel
from app.models.sos_request import SOSUrgency
from app.schemas.priority import (
    BenchmarkScenarioOrderItem,
    PriorityPredictRequest,
    SchedulingBenchmarkResponse,
    SchedulingStrategyMetrics,
)
from app.services.priority_engine import evaluate_emergency_priority, sort_prioritized_key

# Fixed realistic benchmark scenarios ordered newest-last (highest waiting_time = arrived first in FIFO).
BENCHMARK_SCENARIOS: list[dict] = [
    {
        "scenario_id": "SCN-01",
        "label": "Early supply inquiry (1 person, non-medical)",
        "true_urgency_tier": "LOW",
        "request": PriorityPredictRequest(
            emergency_category="Supply Request",
            description="Requesting drinking water delivery status for apartment complex.",
            reported_urgency=SOSUrgency.LOW,
            people_count=1,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=95.0,
            disaster_type=DisasterType.OTHER,
        ),
    },
    {
        "scenario_id": "SCN-02",
        "label": "Minor road debris report",
        "true_urgency_tier": "LOW",
        "request": PriorityPredictRequest(
            emergency_category="Debris Clearing",
            description="Fallen tree branch partially blocking residential driveway.",
            reported_urgency=SOSUrgency.LOW,
            people_count=1,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=80.0,
            disaster_type=DisasterType.FLOOD,
            latitude=19.08,
            longitude=72.88,
            iso3="IND",
            source="GLOFAS",
        ),
    },
    {
        "scenario_id": "SCN-03",
        "label": "Power outage oxygen backup needed (2 elderly)",
        "true_urgency_tier": "MEDIUM",
        "request": PriorityPredictRequest(
            emergency_category="Power Backup",
            description="Two elderly residents need shelter battery check in 2 hours.",
            reported_urgency=SOSUrgency.MEDIUM,
            people_count=2,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=65.0,
            disaster_type=DisasterType.CYCLONE,
            hazard_severity=SeverityLevel.MEDIUM,
            latitude=15.8,
            longitude=80.2,
            iso3="IND",
            source="JTWC",
            severity_value=95.0,
        ),
    },
    {
        "scenario_id": "SCN-04",
        "label": "Moderate flood evacuation (6 people)",
        "true_urgency_tier": "HIGH",
        "request": PriorityPredictRequest(
            emergency_category="Flood Evacuation",
            description="Six residents stranded on upper porch requesting boat transport.",
            reported_urgency=SOSUrgency.HIGH,
            people_count=6,
            medical_assistance_needed=False,
            trapped_indoors=False,
            waiting_time_minutes=45.0,
            disaster_type=DisasterType.FLOOD,
            hazard_severity=SeverityLevel.HIGH,
            latitude=22.57,
            longitude=88.36,
            iso3="IND",
            source="GLOFAS",
        ),
    },
    {
        "scenario_id": "SCN-05",
        "label": "Late-arriving collapsed roof (trapped + injured)",
        "true_urgency_tier": "CRITICAL",
        "request": PriorityPredictRequest(
            emergency_category="Collapsed Structure Rescue",
            description="Four victims trapped indoors under debris with active bleeding.",
            reported_urgency=SOSUrgency.CRITICAL,
            people_count=4,
            medical_assistance_needed=True,
            trapped_indoors=True,
            life_threatening_conditions=["bleeding", "structural collapse"],
            waiting_time_minutes=12.0,
            disaster_type=DisasterType.EARTHQUAKE,
            hazard_severity=SeverityLevel.CRITICAL,
            latitude=35.68,
            longitude=139.69,
            iso3="JPN",
            source="NEIC",
            severity_value=7.4,
            eq_depth_km=12.0,
        ),
    },
    {
        "scenario_id": "SCN-06",
        "label": "Newest cyclone cardiac emergency (trapped + oxygen)",
        "true_urgency_tier": "CRITICAL",
        "request": PriorityPredictRequest(
            emergency_category="Medical Evacuation",
            description="Cardiac patient unconscious with rising water entering ground floor.",
            reported_urgency=SOSUrgency.CRITICAL,
            people_count=3,
            medical_assistance_needed=True,
            trapped_indoors=True,
            life_threatening_conditions=["unconscious", "rising water"],
            waiting_time_minutes=5.0,
            disaster_type=DisasterType.CYCLONE,
            hazard_severity=SeverityLevel.CRITICAL,
            latitude=15.8,
            longitude=80.2,
            iso3="IND",
            source="JTWC",
            severity_value=210.0,
        ),
    },
    {
        "scenario_id": "SCN-07",
        "label": "Wildfire smoke inhalation (10 residents)",
        "true_urgency_tier": "HIGH",
        "request": PriorityPredictRequest(
            emergency_category="Wildfire Evacuation",
            description="Dense smoke reaching community center, 10 people awaiting pickup.",
            reported_urgency=SOSUrgency.HIGH,
            people_count=10,
            medical_assistance_needed=True,
            trapped_indoors=False,
            waiting_time_minutes=20.0,
            disaster_type=DisasterType.FIRE,
            hazard_severity=SeverityLevel.HIGH,
            latitude=-33.86,
            longitude=151.20,
            iso3="AUS",
            source="GWIS",
            severity_value=45000.0,
        ),
    },
    {
        "scenario_id": "SCN-08",
        "label": "Missing GPS caller needing insulin",
        "true_urgency_tier": "HIGH",
        "request": PriorityPredictRequest(
            emergency_category="Medical Assistance",
            description="Elderly diabetic patient running out of insulin after flood cut road.",
            reported_urgency=SOSUrgency.HIGH,
            people_count=2,
            medical_assistance_needed=True,
            trapped_indoors=False,
            waiting_time_minutes=35.0,
        ),
    },
]


def _summarize_strategy(
    name: str,
    ranked_rows: list[dict],
) -> SchedulingStrategyMetrics:
    crit_ranks = [idx + 1 for idx, r in enumerate(ranked_rows) if r["true_urgency_tier"] == "CRITICAL"]
    high_ranks = [idx + 1 for idx, r in enumerate(ranked_rows) if r["true_urgency_tier"] == "HIGH"]
    top_2 = ranked_rows[:2]
    top_3 = ranked_rows[:3]

    return SchedulingStrategyMetrics(
        strategy=name,
        avg_critical_rank=round(sum(crit_ranks) / len(crit_ranks), 2) if crit_ranks else 0.0,
        avg_high_rank=round(sum(high_ranks) / len(high_ranks), 2) if high_ranks else 0.0,
        critical_in_top_2=sum(1 for r in top_2 if r["true_urgency_tier"] == "CRITICAL"),
        critical_in_top_3=sum(1 for r in top_3 if r["true_urgency_tier"] == "CRITICAL"),
        medical_in_top_3=sum(1 for r in top_3 if r["medical_assistance_needed"]),
        people_served_in_top_3=sum(int(r["people_count"]) for r in top_3),
    )


def run_fifo_comparison_benchmark(
    *,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> SchedulingBenchmarkResponse:
    """Compare FIFO scheduling against the proposed explainable prioritization engine."""
    evaluated: list[dict] = []
    for item in BENCHMARK_SCENARIOS:
        req: PriorityPredictRequest = item["request"]
        result = evaluate_emergency_priority(req, models_dir=models_dir)
        evaluated.append(
            {
                "scenario_id": item["scenario_id"],
                "label": item["label"],
                "true_urgency_tier": item["true_urgency_tier"],
                "priority_category": result.priority_category.value,
                "priority_score": result.priority_score,
                "people_count": req.people_count,
                "medical_assistance_needed": req.medical_assistance_needed,
                "waiting_time_minutes": req.waiting_time_minutes,
            }
        )

    fifo_ordered = sorted(evaluated, key=lambda r: -r["waiting_time_minutes"])
    proposed_ordered = sorted(evaluated, key=sort_prioritized_key)

    fifo_rank_map = {r["scenario_id"]: idx + 1 for idx, r in enumerate(fifo_ordered)}
    proposed_rank_map = {r["scenario_id"]: idx + 1 for idx, r in enumerate(proposed_ordered)}

    comparison_items = [
        BenchmarkScenarioOrderItem(
            scenario_id=r["scenario_id"],
            label=r["label"],
            true_urgency_tier=r["true_urgency_tier"],
            priority_category=r["priority_category"],
            priority_score=r["priority_score"],
            people_count=r["people_count"],
            medical_assistance_needed=r["medical_assistance_needed"],
            waiting_time_minutes=r["waiting_time_minutes"],
            fifo_rank=fifo_rank_map[r["scenario_id"]],
            proposed_rank=proposed_rank_map[r["scenario_id"]],
            rank_delta=fifo_rank_map[r["scenario_id"]] - proposed_rank_map[r["scenario_id"]],
        )
        for r in proposed_ordered
    ]

    return SchedulingBenchmarkResponse(
        scenario_count=len(evaluated),
        fifo_metrics=_summarize_strategy("FIFO (Arrival Order)", fifo_ordered),
        proposed_metrics=_summarize_strategy("AI-Assisted Explainable Prioritization", proposed_ordered),
        scenarios=comparison_items,
        methodology_note=(
            "Deterministic comparison across 8 identical scenarios (SCN-01 through SCN-08). "
            "Positive rank_delta indicates how many positions earlier a critical/high emergency is dispatched "
            "relative to arrival-order FIFO."
        ),
    )
