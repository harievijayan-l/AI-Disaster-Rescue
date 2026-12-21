"""Missing value and blank-string diagnostics across features and hazard strata."""

from typing import Any

import pandas as pd


def compute_missing_mask(series: pd.Series) -> pd.Series:
    """Identify true NaNs/None as well as empty, whitespace-only, or sentinel 'null' strings."""
    mask = series.isna()
    if series.dtype == object or pd.api.types.is_string_dtype(series):
        cleaned = series.fillna("").astype(str).str.strip().str.lower()
        mask = mask | cleaned.isin({"", "null", "none", "nan"})
    return mask


def _classify_missing_severity(pct: float) -> str:
    if pct == 0:
        return "COMPLETE"
    if pct < 5.0:
        return "LOW (<5%)"
    if pct < 25.0:
        return "MODERATE (5-25%)"
    if pct < 80.0:
        return "HIGH (25-80%)"
    return "SPARSE (>=80%)"


def analyze_missing_values(df: pd.DataFrame) -> dict[str, Any]:
    """Compute column-wise and hazard-stratified missing value statistics."""
    total_rows = int(len(df))
    if total_rows == 0:
        return {"total_rows": 0, "columns": [], "by_event_type": {}}

    per_column: list[dict[str, Any]] = []
    missing_masks: dict[str, pd.Series] = {}

    for col in df.columns:
        mask = compute_missing_mask(df[col])
        missing_masks[col] = mask
        null_count = int(df[col].isna().sum())
        effective_missing = int(mask.sum())
        blank_or_sentinel = effective_missing - null_count
        pct = round((effective_missing / total_rows) * 100.0, 2)
        per_column.append(
            {
                "column": col,
                "null_count": null_count,
                "blank_or_sentinel_count": blank_or_sentinel,
                "total_missing_count": effective_missing,
                "missing_pct": pct,
                "non_missing_count": total_rows - effective_missing,
                "completeness_tier": _classify_missing_severity(pct),
            }
        )

    per_column.sort(key=lambda item: (-item["total_missing_count"], item["column"]))

    # Stratified missingness for key operational fields across hazard types
    key_fields = ["iso3", "country", "glide", "eventname", "severity_unit", "affected_countries_iso3"]
    available_key_fields = [c for c in key_fields if c in df.columns]
    by_event_type: dict[str, dict[str, Any]] = {}

    if "eventtype" in df.columns and available_key_fields:
        for hazard, idx in df.groupby("eventtype", dropna=False).groups.items():
            hazard_label = str(hazard)
            hazard_n = len(idx)
            field_stats: dict[str, dict[str, Any]] = {}
            for col in available_key_fields:
                miss_cnt = int(missing_masks[col].loc[idx].sum())
                field_stats[col] = {
                    "missing_count": miss_cnt,
                    "missing_pct": round((miss_cnt / hazard_n) * 100.0, 2) if hazard_n else 0.0,
                }
            by_event_type[hazard_label] = {
                "record_count": hazard_n,
                "fields": field_stats,
            }

    columns_with_missing = [c for c in per_column if c["total_missing_count"] > 0]
    total_cells = total_rows * len(df.columns)
    total_missing_cells = sum(c["total_missing_count"] for c in per_column)

    return {
        "total_rows": total_rows,
        "total_columns": len(df.columns),
        "overall_missing_cells_pct": round((total_missing_cells / total_cells) * 100.0, 2),
        "columns_with_missing_count": len(columns_with_missing),
        "columns": per_column,
        "by_event_type": by_event_type,
    }
