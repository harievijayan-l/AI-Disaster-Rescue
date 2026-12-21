"""Explainable AI-assisted emergency prioritization engine reusing Phase 7 ML artifacts."""

import json
from pathlib import Path
import threading
from typing import Any

import joblib

from app.intelligence.ml.features import CLASS_ORDER, build_single_event_features
from app.intelligence.ml.train_evaluate import DEFAULT_MODELS_DIR
from app.models.disaster_event import DisasterType, SeverityLevel
from app.models.priority_assessment import PRIORITY_CATEGORY_RANK, PriorityCategory
from app.models.sos_request import SOSUrgency
from app.schemas.priority import (
    AIPredictionBlock,
    PriorityFactorBreakdown,
    PriorityPredictRequest,
    PriorityPredictResponse,
)

DISASTER_TYPE_TO_GDACS_CODE: dict[DisasterType, str] = {
    DisasterType.EARTHQUAKE: "EQ",
    DisasterType.CYCLONE: "TC",
    DisasterType.FLOOD: "FL",
    DisasterType.FIRE: "WF",
    DisasterType.LANDSLIDE: "FL",
    DisasterType.INDUSTRIAL: "OTHER",
    DisasterType.MEDICAL_EMERGENCY: "OTHER",
    DisasterType.OTHER: "OTHER",
}

SUPPORTED_ML_HAZARD_CODES = frozenset({"EQ", "TC", "FL", "WF", "VO", "DR"})

SCORE_CALIBRATION_NOTICE = (
    "Uncalibrated Scikit-learn model output scores (not calibrated real-world probabilities). "
    "Human officer verification is mandatory before dispatch."
)

# High-risk category keywords (points up to 18)
CATEGORY_SCORES: list[tuple[tuple[str, ...], int, str]] = [
    (
        ("collapse", "structural", "trapped", "entrap", "chemical", "hazmat", "gas leak", "fire", "drown", "rooftop"),
        18,
        "High-lethality emergency category",
    ),
    (
        ("medical", "cardiac", "heart", "oxygen", "trauma", "evacuat", "flood", "earthquake", "cyclone"),
        14,
        "Severe rescue or urgent medical emergency category",
    ),
    (
        ("landslide", "rescue", "missing", "shelter", "stranded", "injury", "power outage"),
        10,
        "Moderate-to-high active response category",
    ),
]

LIFE_THREAT_KEYWORDS: tuple[str, ...] = (
    "unconscious",
    "not breathing",
    "bleeding",
    "drowning",
    "rising water",
    "chest pain",
    "heart attack",
    "oxygen",
    "insulin",
    "collapsed",
    "fire spreading",
    "smoke",
    "gas leak",
    "pregnant",
    "infant",
    "elderly",
    "critical condition",
)

RECOMMENDED_ACTIONS: dict[PriorityCategory, str] = {
    PriorityCategory.CRITICAL: (
        "Immediate Officer Verification & Priority Dispatch (target <10 min) — assign nearest "
        "specialized rescue and medical unit."
    ),
    PriorityCategory.HIGH: (
        "Urgent Officer Triage & Team Assignment (target <30 min) — verify resource availability "
        "and stage dispatch."
    ),
    PriorityCategory.MEDIUM: (
        "Standard Officer Review & Queue Assignment (target <2 hr) — monitor waiting time and "
        "hazard escalation."
    ),
    PriorityCategory.LOW: (
        "Routine Monitoring & Follow-up — re-evaluate automatically if waiting time or hazard "
        "status escalates."
    ),
}

_MODEL_CACHE_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, tuple[float, float, Any, Any, str]] = {}


def clear_model_cache() -> None:
    """Clear in-memory ML artifact cache (useful for tests simulating reload/failure)."""
    with _MODEL_CACHE_LOCK:
        _MODEL_CACHE.clear()


def _load_phase7_artifacts(models_dir: Path) -> tuple[Any, Any, str]:
    """Load persisted Phase 7 preprocessor, classifier, and model name with mtime caching."""
    pre_path = models_dir / "preprocessor.joblib"
    model_path = models_dir / "selected_model.joblib"
    meta_path = models_dir / "model_metadata.json"

    if not pre_path.exists() or not model_path.exists():
        raise FileNotFoundError(f"Phase 7 ML artifacts missing in {models_dir}")

    pre_mtime = pre_path.stat().st_mtime
    model_mtime = model_path.stat().st_mtime
    cache_key = str(models_dir.resolve())

    with _MODEL_CACHE_LOCK:
        cached = _MODEL_CACHE.get(cache_key)
        if cached and cached[0] == pre_mtime and cached[1] == model_mtime:
            return cached[2], cached[3], cached[4]

    preprocessor = joblib.load(pre_path)
    classifier = joblib.load(model_path)

    model_name = classifier.__class__.__name__
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            model_name = str(meta.get("selected_model_name") or model_name)
        except Exception:
            pass

    with _MODEL_CACHE_LOCK:
        _MODEL_CACHE[cache_key] = (pre_mtime, model_mtime, preprocessor, classifier, model_name)
    return preprocessor, classifier, model_name


def _run_ml_severity_inference(
    req: PriorityPredictRequest,
    *,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> AIPredictionBlock:
    """Invoke the saved Phase 7 pipeline when inputs are complete; never fabricate on failure."""
    missing_inputs: list[str] = []
    if req.disaster_type is None:
        missing_inputs.append("disaster_type")
    if req.latitude is None:
        missing_inputs.append("latitude")
    if req.longitude is None:
        missing_inputs.append("longitude")

    if missing_inputs:
        return AIPredictionBlock(
            ai_available=False,
            model_name=None,
            predicted_severity_level=None,
            uncalibrated_class_scores=None,
            score_calibration_notice=SCORE_CALIBRATION_NOTICE,
            used_fallback=True,
            fallback_reason=f"Missing required ML input feature(s): {', '.join(missing_inputs)}",
        )

    gdacs_code = DISASTER_TYPE_TO_GDACS_CODE.get(req.disaster_type, "OTHER")
    if gdacs_code not in SUPPORTED_ML_HAZARD_CODES:
        return AIPredictionBlock(
            ai_available=False,
            model_name=None,
            predicted_severity_level=None,
            uncalibrated_class_scores=None,
            score_calibration_notice=SCORE_CALIBRATION_NOTICE,
            used_fallback=True,
            fallback_reason=(
                f"Hazard type '{req.disaster_type.value}' is outside Phase 7 GDACS training domain; "
                "using deterministic safety fallback rules."
            ),
        )

    try:
        preprocessor, classifier, model_name = _load_phase7_artifacts(models_dir)
        feature_row = build_single_event_features(
            {
                "eventtype": gdacs_code,
                "source": req.source or "UNKNOWN",
                "iso3_clean": (req.iso3 or "UNK").upper(),
                "latitude": req.latitude,
                "longitude": req.longitude,
                "affected_countries_count": req.affected_countries_count,
                "severity_value": req.severity_value,
                "eq_depth_km": req.eq_depth_km,
            }
        )
        X_transformed = preprocessor.transform(feature_row)
        predicted_level = str(classifier.predict(X_transformed)[0]).upper()

        scores: dict[str, float] | None = None
        if hasattr(classifier, "predict_proba"):
            raw_scores = classifier.predict_proba(X_transformed)[0]
            classes = [str(c).upper() for c in classifier.classes_]
            scores = {
                cls_name: (
                    round(float(raw_scores[classes.index(cls_name)]), 4)
                    if cls_name in classes
                    else 0.0
                )
                for cls_name in CLASS_ORDER
            }

        return AIPredictionBlock(
            ai_available=True,
            model_name=model_name,
            predicted_severity_level=predicted_level,
            uncalibrated_class_scores=scores,
            score_calibration_notice=SCORE_CALIBRATION_NOTICE,
            used_fallback=False,
            fallback_reason=None,
        )
    except Exception as exc:
        return AIPredictionBlock(
            ai_available=False,
            model_name=None,
            predicted_severity_level=None,
            uncalibrated_class_scores=None,
            score_calibration_notice=SCORE_CALIBRATION_NOTICE,
            used_fallback=True,
            fallback_reason=f"ML inference unavailable ({exc.__class__.__name__}); applied deterministic fallback rules.",
        )


def classify_priority_category(score: int) -> PriorityCategory:
    """Map clamped 0-100 priority score to the canonical 4-tier priority category."""
    if score >= 75:
        return PriorityCategory.CRITICAL
    if score >= 55:
        return PriorityCategory.HIGH
    if score >= 30:
        return PriorityCategory.MEDIUM
    return PriorityCategory.LOW


def default_score_for_category(category: PriorityCategory) -> int:
    """Default representative score when an officer overrides category without specifying a score."""
    return {
        PriorityCategory.CRITICAL: 90,
        PriorityCategory.HIGH: 65,
        PriorityCategory.MEDIUM: 45,
        PriorityCategory.LOW: 20,
    }[category]


def evaluate_emergency_priority(
    req: PriorityPredictRequest,
    *,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> PriorityPredictResponse:
    """Compute explainable 4-tier emergency priority using Phase 7 ML + transparent safety factors."""
    reasons: list[str] = []

    # Factor 1: Emergency Category (0..18)
    cat_lower = req.emergency_category.lower()
    cat_points = 5
    cat_reason = f"Standard emergency category '{req.emergency_category}' (+5)"
    for keywords, pts, label in CATEGORY_SCORES:
        if any(kw in cat_lower for kw in keywords):
            cat_points = pts
            cat_reason = f"{label}: '{req.emergency_category}' (+{pts})"
            break
    reasons.append(cat_reason)

    # Factor 2: Predicted Severity (0..25) — AI pipeline or transparent deterministic fallback
    ai_block = _run_ml_severity_inference(req, models_dir=models_dir)
    if ai_block.ai_available and ai_block.predicted_severity_level:
        level_map = {"RED": 25, "ORANGE": 17, "GREEN": 5}
        if ai_block.uncalibrated_class_scores:
            weighted_sev = (
                ai_block.uncalibrated_class_scores.get("RED", 0.0) * 25.0
                + ai_block.uncalibrated_class_scores.get("ORANGE", 0.0) * 17.0
                + ai_block.uncalibrated_class_scores.get("GREEN", 0.0) * 5.0
            )
            severity_points = int(round(max(0.0, min(25.0, weighted_sev))))
        else:
            severity_points = level_map.get(ai_block.predicted_severity_level, 10)
        reasons.append(
            f"AI model ({ai_block.model_name}) estimated severity '{ai_block.predicted_severity_level}' "
            f"(+{severity_points}; uncalibrated score, human verification required)"
        )
        # Conservative life-safety guard: never allow an uncalibrated ML estimate to
        # downgrade a reported CRITICAL emergency involving trapped or medical victims.
        if (
            req.reported_urgency == SOSUrgency.CRITICAL
            and (req.trapped_indoors or req.medical_assistance_needed)
            and severity_points < 20
        ):
            severity_points = 20
            reasons.append(
                "Life-safety floor raised severity contribution to +20 because caller reported "
                "CRITICAL urgency with trapped/medical conditions"
            )
    else:
        fallback_urgency_map = {
            SOSUrgency.CRITICAL: 24,
            SOSUrgency.HIGH: 16,
            SOSUrgency.MEDIUM: 9,
            SOSUrgency.LOW: 3,
        }
        if req.reported_urgency is not None:
            severity_points = fallback_urgency_map[req.reported_urgency]
            reasons.append(
                f"Fallback severity rule from reported urgency '{req.reported_urgency.value}' "
                f"(+{severity_points}; {ai_block.fallback_reason})"
            )
        elif req.hazard_severity is not None:
            sev_fallback_map = {
                SeverityLevel.CRITICAL: 22,
                SeverityLevel.HIGH: 15,
                SeverityLevel.MEDIUM: 9,
                SeverityLevel.LOW: 4,
            }
            severity_points = sev_fallback_map[req.hazard_severity]
            reasons.append(
                f"Fallback severity rule from linked hazard severity '{req.hazard_severity.value}' "
                f"(+{severity_points}; {ai_block.fallback_reason})"
            )
        else:
            severity_points = 10
            reasons.append(
                f"Conservative baseline fallback severity (+10; missing urgency and ML prediction: {ai_block.fallback_reason})"
            )

    # Factor 3: Number of People Affected (0..15)
    p = req.people_count
    if p >= 51:
        people_points = 15
    elif p >= 16:
        people_points = 12
    elif p >= 5:
        people_points = 9
    elif p >= 2:
        people_points = 5
    else:
        people_points = 2
    reasons.append(f"{p} person(s) affected (+{people_points})")

    # Factor 4: Medical Assistance Requirement (0..15)
    medical_points = 15 if req.medical_assistance_needed else 0
    if req.medical_assistance_needed:
        reasons.append("Medical assistance required (+15)")

    # Factor 5: Life-Threatening Conditions (0..18)
    life_points = 0
    matched_threats: list[str] = []
    if req.trapped_indoors:
        life_points += 12
        matched_threats.append("trapped indoors")
    if req.life_threatening_conditions:
        life_points += min(12, 6 * len(req.life_threatening_conditions))
        matched_threats.extend(req.life_threatening_conditions[:3])

    desc_lower = (req.description or "").lower()
    keyword_hits = [kw for kw in LIFE_THREAT_KEYWORDS if kw in desc_lower]
    if keyword_hits:
        life_points += min(8, 4 * len(keyword_hits))
        matched_threats.extend(keyword_hits[:3])

    life_points = min(18, life_points)
    if life_points > 0:
        reasons.append(
            f"Life-threatening indicators detected ({', '.join(dict.fromkeys(matched_threats))}) (+{life_points})"
        )

    # Factor 6: Waiting Time — Starvation Prevention (0..10)
    wait_min = req.waiting_time_minutes
    if wait_min >= 120:
        wait_points = 10
    elif wait_min >= 60:
        wait_points = 7
    elif wait_min >= 30:
        wait_points = 4
    elif wait_min >= 15:
        wait_points = 2
    else:
        wait_points = 0
    if wait_points > 0:
        reasons.append(f"Elapsed waiting time {wait_min:.0f} min (+{wait_points})")

    # Factor 7: Location & Hazard Information (0..10)
    loc_hazard_points = 0
    loc_notes: list[str] = []
    if req.hazard_severity is not None:
        h_pts = {
            SeverityLevel.CRITICAL: 7,
            SeverityLevel.HIGH: 5,
            SeverityLevel.MEDIUM: 3,
            SeverityLevel.LOW: 1,
        }[req.hazard_severity]
        loc_hazard_points += h_pts
        loc_notes.append(f"hazard severity {req.hazard_severity.value}")
    if req.disaster_type in (
        DisasterType.FLOOD,
        DisasterType.EARTHQUAKE,
        DisasterType.CYCLONE,
        DisasterType.FIRE,
        DisasterType.INDUSTRIAL,
    ):
        loc_hazard_points += 3
        loc_notes.append(f"high-impact hazard {req.disaster_type.value}")
    if req.latitude is None or req.longitude is None:
        loc_notes.append("GPS coordinates missing (verify caller location)")
    loc_hazard_points = min(10, loc_hazard_points)
    if loc_notes:
        reasons.append(f"Location & hazard context: {', '.join(loc_notes)} (+{loc_hazard_points})")

    total_raw = (
        cat_points
        + severity_points
        + people_points
        + medical_points
        + life_points
        + wait_points
        + loc_hazard_points
    )
    final_score = max(0, min(100, int(total_raw)))
    category = classify_priority_category(final_score)

    return PriorityPredictResponse(
        priority_score=final_score,
        priority_category=category,
        reasons=reasons,
        factor_breakdown=PriorityFactorBreakdown(
            emergency_category=cat_points,
            predicted_severity=severity_points,
            people_affected=people_points,
            medical_assistance=medical_points,
            life_threatening_conditions=life_points,
            waiting_time=wait_points,
            location_and_hazard=loc_hazard_points,
        ),
        ai_prediction=ai_block,
        recommended_action=RECOMMENDED_ACTIONS[category],
        requires_officer_verification=True,
    )


def sort_prioritized_key(item: dict[str, Any] | Any) -> tuple[int, int, float]:
    """Canonical ordering: CRITICAL -> HIGH -> MEDIUM -> LOW, score desc, wait desc."""
    if isinstance(item, dict):
        cat = item["priority_category"]
        score = int(item["priority_score"])
        wait = float(item["waiting_time_minutes"])
    else:
        cat = item.priority_category
        score = int(item.priority_score)
        wait = float(item.waiting_time_minutes)
    cat_enum = cat if isinstance(cat, PriorityCategory) else PriorityCategory(str(cat))
    return (PRIORITY_CATEGORY_RANK[cat_enum], -score, -wait)
