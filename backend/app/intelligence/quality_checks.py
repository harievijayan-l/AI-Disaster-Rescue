"""Comprehensive data quality validation for raw disaster datasets."""

from typing import Any

import pandas as pd

EXPECTED_EVENT_TYPES = frozenset({"EQ", "TC", "FL", "VO", "WF", "DR"})
EXPECTED_ALERT_LEVELS = frozenset({"Green", "Orange", "Red"})


def run_data_quality_checks(df: pd.DataFrame) -> dict[str, Any]:
    """Run domain, geospatial, temporal, and schema quality checks on raw records."""
    row_count = int(len(df))
    col_count = int(len(df.columns))

    dtypes = {col: str(dtype) for col, dtype in df.dtypes.items()}

    # Coordinate checks
    lat = pd.to_numeric(df.get("latitude"), errors="coerce")
    lon = pd.to_numeric(df.get("longitude"), errors="coerce")
    invalid_lat_count = int(((lat < -90) | (lat > 90) | lat.isna()).sum()) if row_count else 0
    invalid_lon_count = int(((lon < -180) | (lon > 180) | lon.isna()).sum()) if row_count else 0
    null_island_count = int(((lat == 0) & (lon == 0)).sum()) if row_count else 0

    # Domain categorical checks
    observed_types = {
        str(val) for val in df.get("eventtype", pd.Series(dtype=object)).dropna().unique()
    }
    unexpected_event_types = sorted(observed_types - EXPECTED_EVENT_TYPES)

    observed_alerts = {
        str(val) for val in df.get("alertlevel", pd.Series(dtype=object)).dropna().unique()
    }
    unexpected_alert_levels = sorted(observed_alerts - EXPECTED_ALERT_LEVELS)

    # Temporal parseability & chronological ordering
    from_dt = pd.to_datetime(df.get("fromdate"), errors="coerce", utc=True)
    to_dt = pd.to_datetime(df.get("todate"), errors="coerce", utc=True)
    mod_dt = pd.to_datetime(df.get("datemodified"), errors="coerce", utc=True)

    unparseable_dates = {
        "fromdate": int(from_dt.isna().sum()) if row_count else 0,
        "todate": int(to_dt.isna().sum()) if row_count else 0,
        "datemodified": int(mod_dt.isna().sum()) if row_count else 0,
    }
    chronological_inversions = int(((to_dt < from_dt) & to_dt.notna() & from_dt.notna()).sum()) if row_count else 0

    # Numeric sanity checks
    alertscore = pd.to_numeric(df.get("alertscore"), errors="coerce")
    severity_val = pd.to_numeric(df.get("severity_value"), errors="coerce")
    negative_alertscore_count = int((alertscore < 0).sum()) if row_count else 0
    negative_severity_count = int((severity_val < 0).sum()) if row_count else 0

    # Empty / constant / whitespace diagnostics
    constant_or_empty_columns: list[dict[str, Any]] = []
    whitespace_columns: dict[str, int] = {}
    for col in df.columns:
        series = df[col]
        if series.dtype == object or pd.api.types.is_string_dtype(series):
            non_null = series.dropna().astype(str)
            leading_or_trailing = int((non_null != non_null.str.strip()).sum())
            if leading_or_trailing > 0:
                whitespace_columns[col] = leading_or_trailing

        nunique = int(series.dropna().astype(str).nunique())
        non_empty = int(series.dropna().astype(str).str.strip().ne("").sum())
        if non_empty == 0:
            constant_or_empty_columns.append({"column": col, "issue": "100% empty or null"})
        elif nunique == 1:
            constant_or_empty_columns.append(
                {
                    "column": col,
                    "issue": "constant single value across non-null records",
                    "unique_value": str(series.dropna().iloc[0]),
                }
            )

    min_date = from_dt.min().isoformat() if from_dt.notna().any() else None
    max_date = to_dt.max().isoformat() if to_dt.notna().any() else None

    return {
        "row_count": row_count,
        "column_count": col_count,
        "dtypes": dtypes,
        "date_coverage_utc": {"earliest_fromdate": min_date, "latest_todate": max_date},
        "geospatial_checks": {
            "invalid_latitude_count": invalid_lat_count,
            "invalid_longitude_count": invalid_lon_count,
            "null_island_0_0_count": null_island_count,
            "geometry_types": {
                str(k): int(v) for k, v in df["geometry_type"].value_counts(dropna=False).items()
            }
            if "geometry_type" in df.columns
            else {},
        },
        "domain_checks": {
            "unexpected_event_types": unexpected_event_types,
            "unexpected_alert_levels": unexpected_alert_levels,
            "negative_alertscore_count": negative_alertscore_count,
            "negative_severity_value_count": negative_severity_count,
        },
        "temporal_checks": {
            "unparseable_dates": unparseable_dates,
            "todate_before_fromdate_count": chronological_inversions,
        },
        "constant_or_empty_columns": constant_or_empty_columns,
        "whitespace_padded_counts": whitespace_columns,
    }
