"""Leak-free feature engineering and target definition for emergency priority classification."""

import re
from typing import Any

import numpy as np
import pandas as pd

TARGET_COLUMN = "alertlevel"
CLASS_ORDER: list[str] = ["GREEN", "ORANGE", "RED"]
PRIORITY_WEIGHTS: dict[str, float] = {
    "GREEN": 15.0,
    "ORANGE": 55.0,
    "RED": 100.0,
}

# Exact regex extracting ONLY physical seismic depth (km) from EQ severity_text;
# all alert/impact phrasing (e.g., "Green impact", "Red alert") is discarded.
EQ_DEPTH_REGEX = re.compile(r"Depth:\s*([0-9]+(?:\.[0-9]+)?)\s*km", re.IGNORECASE)

CATEGORICAL_LOW_CARD = ["eventtype", "source"]
CATEGORICAL_HIGH_CARD = ["iso3_clean"]
NUMERIC_FEATURES = [
    "latitude",
    "longitude",
    "abs_latitude",
    "affected_countries_count",
    "eq_magnitude",
    "eq_depth_km",
    "tc_wind_kmh",
    "wf_area_ha_log1p",
    "dr_area_km2_log1p",
]
ALL_MODEL_FEATURES = CATEGORICAL_LOW_CARD + CATEGORICAL_HIGH_CARD + NUMERIC_FEATURES

# Exhaustive leakage audit documenting every excluded column from gdacs_disasters_cleaned.csv.
EXCLUDED_LEAKAGE_AUDIT: list[dict[str, str]] = [
    {
        "column": "alertscore",
        "category": "Direct target leakage",
        "reason": "1:1 deterministic encoding of alertlevel (GREEN=1, ORANGE=2, RED=3).",
    },
    {
        "column": "episodealertlevel, episodealertscore",
        "category": "Direct target leakage",
        "reason": "Derived directly from the same upstream GDACS alert scoring system.",
    },
    {
        "column": "severity_text",
        "category": "Text label leakage",
        "reason": "Contains literal target words (e.g. 'Green impact for forestfire'); only numeric EQ depth_km is extracted.",
    },
    {
        "column": "glide, has_glide_code",
        "category": "Post-hoc leakage",
        "reason": "GLIDE identifiers are assigned after severe escalation (0.3% GREEN vs 75.5% ORANGE / 81.1% RED).",
    },
    {
        "column": "eventname, has_named_event",
        "category": "Post-hoc leakage",
        "reason": "Official disaster names are assigned disproportionately to major storms/events after impact escalation.",
    },
    {
        "column": "event_year, event_month, fromdate, todate, datemodified",
        "category": "Sampling-window leakage",
        "reason": "Stratified API fetch windows put 99.7% of GREEN records in 2026 vs RED/ORANGE spanning 2018-2026.",
    },
    {
        "column": "duration_hours",
        "category": "Post-hoc leakage",
        "reason": "Total event duration is unknown at initial emergency triage time.",
    },
    {
        "column": "is_severity_outlier_iqr, is_severity_outlier_mad",
        "category": "Split leakage",
        "reason": "Computed globally across all rows prior to train/validation/test splitting.",
    },
    {
        "column": "eventid, episodeid, iscurrent, report_url, name, description",
        "category": "Identifier / free-text leakage",
        "reason": "Administrative identifiers, lifecycle flags, and free text excluded from tabular baseline.",
    },
    {
        "column": "severity_value (raw mixed unit)",
        "category": "Unit heterogeneity",
        "reason": "Split into unit-consistent hazard-specific columns (eq_magnitude, tc_wind_kmh, wf_area_ha_log1p, dr_area_km2_log1p).",
    },
]


def extract_eq_depth_km(severity_text: Any, eventtype: Any) -> float:
    """Extract numeric seismic focal depth in km strictly for earthquakes; NaN otherwise."""
    if str(eventtype).upper() != "EQ" or not isinstance(severity_text, str):
        return float("nan")
    match = EQ_DEPTH_REGEX.search(severity_text)
    return float(match.group(1)) if match else float("nan")


def build_feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Construct the strictly leak-free feature DataFrame available at initial event detection."""
    work = df.copy()
    eventtype = work["eventtype"].astype(str).str.upper().str.strip()
    sev = pd.to_numeric(work.get("severity_value"), errors="coerce")
    lat = pd.to_numeric(work.get("latitude"), errors="coerce")
    lon = pd.to_numeric(work.get("longitude"), errors="coerce")

    features = pd.DataFrame(index=work.index)
    features["eventtype"] = eventtype
    features["source"] = (
        work["source"].fillna("UNKNOWN").astype(str).str.strip().str.upper()
        if "source" in work.columns
        else "UNKNOWN"
    )
    features["iso3_clean"] = (
        work["iso3_clean"].fillna("UNK").astype(str).str.strip().str.upper()
        if "iso3_clean" in work.columns
        else "UNK"
    )
    features["latitude"] = lat
    features["longitude"] = lon
    features["abs_latitude"] = lat.abs()
    features["affected_countries_count"] = pd.to_numeric(
        work.get("affected_countries_count"), errors="coerce"
    )

    # Unit-consistent hazard-stratified numeric physical measurements (NaN where inapplicable).
    features["eq_magnitude"] = np.where(eventtype == "EQ", sev, np.nan)
    features["eq_depth_km"] = [
        extract_eq_depth_km(txt, et)
        for txt, et in zip(
            work.get("severity_text", pd.Series(index=work.index, dtype=object)),
            eventtype,
        )
    ]
    features["tc_wind_kmh"] = np.where(eventtype == "TC", sev, np.nan)
    features["wf_area_ha_log1p"] = np.where(
        (eventtype == "WF") & sev.notna() & (sev >= 0),
        np.log1p(np.maximum(sev.fillna(0.0), 0.0)),
        np.nan,
    )
    features["dr_area_km2_log1p"] = np.where(
        (eventtype == "DR") & sev.notna() & (sev >= 0),
        np.log1p(np.maximum(sev.fillna(0.0), 0.0)),
        np.nan,
    )

    return features[ALL_MODEL_FEATURES]


def build_single_event_features(payload: dict[str, Any]) -> pd.DataFrame:
    """Convert one incoming API/CLI emergency event dict into the leak-free model schema."""
    row = pd.DataFrame(
        [
            {
                "eventtype": payload.get("eventtype", "EQ"),
                "source": payload.get("source", "UNKNOWN"),
                "iso3_clean": payload.get("iso3_clean") or payload.get("iso3") or "UNK",
                "latitude": payload.get("latitude"),
                "longitude": payload.get("longitude"),
                "affected_countries_count": payload.get("affected_countries_count", 1),
                "severity_value": payload.get("severity_value"),
                "severity_text": (
                    f"Depth:{payload['eq_depth_km']}km"
                    if payload.get("eq_depth_km") is not None
                    else payload.get("severity_text")
                ),
            }
        ]
    )
    return build_feature_matrix(row)


def compute_priority_score(probabilities: dict[str, float]) -> float:
    """Compute a transparent 0-100 operational priority score from predicted class probabilities."""
    weighted = sum(
        float(probabilities.get(cls_name, 0.0)) * PRIORITY_WEIGHTS[cls_name]
        for cls_name in CLASS_ORDER
    )
    return round(max(0.0, min(100.0, weighted)), 2)
