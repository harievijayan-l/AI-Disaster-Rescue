"""IQR and Modified Z-score (MAD) outlier analysis, globally and stratified by hazard type."""

from typing import Any

import numpy as np
import pandas as pd


def _detect_series_outliers(series: pd.Series) -> dict[str, Any]:
    """Run Tukey 1.5xIQR fence and MAD Modified Z-score (|M| > 3.5) outlier checks."""
    clean = pd.to_numeric(series, errors="coerce").dropna()
    count = int(len(clean))
    if count < 4:
        return {
            "non_null_count": count,
            "min": float(clean.min()) if count else None,
            "max": float(clean.max()) if count else None,
            "iqr_outlier_count": 0,
            "mad_outlier_count": 0,
            "iqr_lower_fence": None,
            "iqr_upper_fence": None,
        }

    q1 = float(clean.quantile(0.25))
    median = float(clean.median())
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr

    iqr_mask = (clean < lower_fence) | (clean > upper_fence)
    iqr_outliers = clean[iqr_mask]

    # Robust MAD-based Modified Z-score (Iglewicz & Hoaglin 1993)
    abs_dev = (clean - median).abs()
    mad = float(abs_dev.median())
    if mad > 0:
        mod_z = 0.6745 * (clean - median) / mad
        mad_outliers = clean[mod_z.abs() > 3.5]
    else:
        mad_outliers = pd.Series(dtype=float)

    return {
        "non_null_count": count,
        "min": round(float(clean.min()), 4),
        "q1": round(q1, 4),
        "median": round(median, 4),
        "q3": round(q3, 4),
        "max": round(float(clean.max()), 4),
        "iqr": round(iqr, 4),
        "iqr_lower_fence": round(lower_fence, 4),
        "iqr_upper_fence": round(upper_fence, 4),
        "iqr_outlier_count": int(len(iqr_outliers)),
        "iqr_outlier_pct": round((len(iqr_outliers) / count) * 100.0, 2),
        "mad_outlier_count": int(len(mad_outliers)),
        "mad_outlier_pct": round((len(mad_outliers) / count) * 100.0, 2),
        "sample_high_outliers": sorted([round(float(v), 4) for v in iqr_outliers.nlargest(5)]),
    }


def analyze_outliers(df: pd.DataFrame) -> dict[str, Any]:
    """Compute global metric outliers and unit-consistent hazard-stratified severity outliers."""
    working = df.copy()
    if "duration_hours" not in working.columns:
        from_dt = pd.to_datetime(working.get("fromdate"), errors="coerce", utc=True)
        to_dt = pd.to_datetime(working.get("todate"), errors="coerce", utc=True)
        working["duration_hours"] = (to_dt - from_dt).dt.total_seconds() / 3600.0

    global_metrics = ["alertscore", "episodealertscore", "duration_hours", "affected_countries_count"]
    global_summary = {
        col: _detect_series_outliers(working[col])
        for col in global_metrics
        if col in working.columns
    }

    # Stratify severity_value by hazard type so incompatible physical units (M, km/h, ha, km2) are never mixed.
    severity_by_hazard: dict[str, dict[str, Any]] = {}
    if {"eventtype", "severity_value"}.issubset(working.columns):
        for hazard, grp in working.groupby("eventtype", dropna=False):
            unit = (
                str(grp["severity_unit"].dropna().iloc[0]).strip()
                if "severity_unit" in grp.columns and grp["severity_unit"].dropna().any()
                else ""
            )
            stats_dict = _detect_series_outliers(grp["severity_value"])
            stats_dict["unit"] = unit or "unlabeled"
            severity_by_hazard[str(hazard)] = stats_dict

    return {
        "methodology": (
            "Tukey 1.5*IQR fences plus MAD Modified Z-score (|M| > 3.5); "
            "severity_value is stratified strictly by eventtype to avoid mixing incompatible physical units."
        ),
        "global_metrics": global_summary,
        "severity_value_by_hazard": severity_by_hazard,
    }
