"""Deterministic, non-destructive preprocessing pipeline with documented decisions."""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

ALERT_SEVERITY_RANK = {"GREEN": 1, "ORANGE": 2, "RED": 3}

HAZARD_FULL_NAMES = {
    "EQ": "Earthquake",
    "TC": "Tropical Cyclone",
    "FL": "Flood",
    "WF": "Wildfire",
    "VO": "Volcano",
    "DR": "Drought",
}


@dataclass(frozen=True)
class PreprocessingDecision:
    """Audit entry explaining a preprocessing transformation and its measured impact."""

    decision_id: str
    rule_name: str
    columns_affected: list[str]
    action: str
    rationale: str
    before_metric: str
    after_metric: str


def _flag_iqr_mad_per_group(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Compute boolean IQR and MAD outlier flags on severity_value stratified by eventtype."""
    iqr_flags = pd.Series(False, index=df.index)
    mad_flags = pd.Series(False, index=df.index)

    for _hazard, idx in df.groupby("eventtype", dropna=False).groups.items():
        vals = pd.to_numeric(df.loc[idx, "severity_value"], errors="coerce")
        valid = vals.dropna()
        if len(valid) < 4:
            continue
        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        iqr_flags.loc[valid.index] = (valid < lower) | (valid > upper)

        med = float(valid.median())
        mad = float((valid - med).abs().median())
        if mad > 0:
            mod_z = 0.6745 * (valid - med) / mad
            mad_flags.loc[valid.index] = mod_z.abs() > 3.5

    return iqr_flags, mad_flags


def preprocess_gdacs_dataframe(
    raw_df: pd.DataFrame,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Clean and standardize raw flattened GDACS records without mutating raw source files."""
    df = raw_df.copy(deep=True)
    decisions: list[PreprocessingDecision] = []

    initial_rows = int(len(df))
    initial_cols = int(len(df.columns))

    # DEC-01: Drop dead/constant columns (sourceid 100% empty; single-value GeoJSON 'Class')
    dropped_cols: list[str] = []
    for candidate in ("raw_index", "sourceid", "hazard_class"):
        if candidate in df.columns:
            non_empty = int(df[candidate].dropna().astype(str).str.strip().ne("").sum())
            nunique = int(df[candidate].dropna().astype(str).nunique())
            if candidate == "raw_index" or non_empty == 0 or nunique <= 1:
                dropped_cols.append(candidate)

    if dropped_cols:
        df = df.drop(columns=dropped_cols)
    decisions.append(
        PreprocessingDecision(
            decision_id="DEC-01",
            rule_name="Remove zero-information and internal parser columns",
            columns_affected=dropped_cols,
            action=f"Dropped columns: {', '.join(dropped_cols)}",
            rationale=(
                "'sourceid' is 100% empty across the upstream API feed, 'hazard_class' holds a single "
                "constant GeoJSON wrapper class, and 'raw_index' is only a pre-clean row cursor."
            ),
            before_metric=f"{initial_cols} columns",
            after_metric=f"{len(df.columns)} columns",
        )
    )

    # DEC-02: Normalize whitespace, casing, and explicit NaNs across categoricals
    string_cols = [
        c
        for c in df.columns
        if df[c].dtype == object or pd.api.types.is_string_dtype(df[c])
    ]
    trimmed_cells = 0
    for col in string_cols:
        raw_vals = df[col].dropna().astype(str)
        trimmed_cells += int((raw_vals != raw_vals.str.strip()).sum())
        df[col] = df[col].apply(
            lambda v: np.nan
            if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip().lower() in {"", "null", "none", "nan"}
            else str(v).strip()
        )

    df["eventtype"] = df["eventtype"].str.upper()
    df["alertlevel"] = df["alertlevel"].str.upper()
    df["episodealertlevel"] = df["episodealertlevel"].str.upper()
    df["iso3"] = df["iso3"].apply(lambda v: v.upper() if isinstance(v, str) else v)
    df["hazard_label"] = df["eventtype"].map(HAZARD_FULL_NAMES).fillna(df["eventtype"])

    decisions.append(
        PreprocessingDecision(
            decision_id="DEC-02",
            rule_name="Standardize string whitespace, sentinel nulls, and canonical casing",
            columns_affected=["eventtype", "alertlevel", "episodealertlevel", "iso3", "country"],
            action="Trimmed padding, normalized blank/sentinel strings to NaN, uppercased codes/labels, mapped hazard_label.",
            rationale="Ensures uniform grouping across API slices without losing missing-value provenance.",
            before_metric=f"{trimmed_cells} whitespace-padded cells",
            after_metric="0 whitespace-padded cells; standardized categorical labels",
        )
    )

    # DEC-03: Parse UTC timestamps & derive duration_hours and temporal features
    for col in ("fromdate", "todate", "datemodified"):
        df[col] = pd.to_datetime(df[col], errors="coerce", utc=True)

    valid_dur = df["todate"].notna() & df["fromdate"].notna()
    raw_hours = (df["todate"] - df["fromdate"]).dt.total_seconds() / 3600.0
    negative_dur_count = int((raw_hours[valid_dur] < 0).sum())
    df["duration_hours"] = np.where(valid_dur, np.maximum(0.0, raw_hours), np.nan)
    df["event_year"] = df["fromdate"].dt.year
    df["event_month"] = df["fromdate"].dt.strftime("%Y-%m")

    decisions.append(
        PreprocessingDecision(
            decision_id="DEC-03",
            rule_name="Parse UTC ISO-8601 timestamps and compute non-negative duration_hours",
            columns_affected=["fromdate", "todate", "datemodified", "duration_hours"],
            action="Converted timestamps to UTC, clamped negative duration anomalies to 0, extracted event_year/event_month.",
            rationale="Enables reproducible time-series EDA without synthetic date imputation.",
            before_metric=f"Raw string timestamps ({negative_dur_count} inverted durations)",
            after_metric="Timezone-aware UTC timestamps + derived duration_hours",
        )
    )

    # DEC-04: Coerce numerics & validate WGS84 coordinates without fabricating coords
    for num_col in ("latitude", "longitude", "alertscore", "episodealertscore", "severity_value"):
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

    valid_coord_mask = (
        df["latitude"].between(-90.0, 90.0)
        & df["longitude"].between(-180.0, 180.0)
    )
    dropped_invalid_coords = int((~valid_coord_mask).sum())
    if dropped_invalid_coords > 0:
        df = df.loc[valid_coord_mask].copy()

    decisions.append(
        PreprocessingDecision(
            decision_id="DEC-04",
            rule_name="Validate WGS84 coordinates and numeric types",
            columns_affected=["latitude", "longitude", "alertscore", "episodealertscore", "severity_value"],
            action=f"Coerced numeric metrics cleanly; dropped {dropped_invalid_coords} records outside WGS84 bounds.",
            rationale="Coordinates cannot be safely guessed; invalid points must never appear on emergency maps.",
            before_metric=f"{initial_rows} rows before coordinate validation",
            after_metric=f"{len(df)} coordinate-valid rows",
        )
    )

    # DEC-05: Deduplicate business key (eventtype, eventid), retaining latest highest-severity state
    before_dedup = int(len(df))
    df["_alert_rank"] = df["alertlevel"].map(ALERT_SEVERITY_RANK).fillna(0)
    df["_episode_num"] = pd.to_numeric(df["episodeid"], errors="coerce").fillna(-1)
    df = df.sort_values(
        by=["datemodified", "_alert_rank", "_episode_num"],
        ascending=[False, False, False],
        na_position="last",
    )
    df = df.drop_duplicates(subset=["eventtype", "eventid"], keep="first").drop(
        columns=["_alert_rank", "_episode_num"]
    )
    after_dedup = int(len(df))
    removed_dups = before_dedup - after_dedup

    decisions.append(
        PreprocessingDecision(
            decision_id="DEC-05",
            rule_name="Deduplicate multi-page/escalated (eventtype, eventid) duplicates",
            columns_affected=["eventtype", "eventid", "episodeid", "alertlevel", "datemodified"],
            action=(
                f"Retained the latest highest-severity observation per (eventtype, eventid) "
                f"sorted by datemodified desc, alert_rank desc, episodeid desc."
            ),
            rationale=(
                "Avoids counting escalated/repeated upstream event alerts twice in label "
                "distributions and downstream ML evaluation splits."
            ),
            before_metric=f"{before_dedup} rows",
            after_metric=f"{after_dedup} unique disasters ({removed_dups} duplicates removed)",
        )
    )

    # DEC-06: Handle missing regional metadata honestly and flag extreme outliers without dropping them
    offshore_unmatched = int(df["iso3"].isna().sum())
    df["country_clean"] = df["country"].fillna("UNSPECIFIED / MARITIME")
    df["iso3_clean"] = df["iso3"].fillna("UNK")
    df["has_glide_code"] = df["glide"].notna()
    df["has_named_event"] = df["eventname"].notna()

    iqr_flags, mad_flags = _flag_iqr_mad_per_group(df)
    df["is_severity_outlier_iqr"] = iqr_flags
    df["is_severity_outlier_mad"] = mad_flags
    df = df.sort_values(by="fromdate", ascending=False, na_position="last").reset_index(drop=True)

    decisions.append(
        PreprocessingDecision(
            decision_id="DEC-06",
            rule_name="Retain extreme hazard outliers with diagnostic flags; tag missing geography without fabrication",
            columns_affected=[
                "country_clean",
                "iso3_clean",
                "has_glide_code",
                "has_named_event",
                "is_severity_outlier_iqr",
                "is_severity_outlier_mad",
            ],
            action=(
                "Added UNK/UNSPECIFIED labels for offshore/unmapped ISO3 rows, boolean completeness flags "
                "for sparse columns (glide/eventname), and non-destructive IQR/MAD outlier indicator flags."
            ),
            rationale=(
                "Catastrophic Red events (major quakes, Category 5 cyclones, mega-fires) appear as statistical "
                "extremes; preserving them is essential for accurate rescue intelligence rather than winsorizing reality."
            ),
            before_metric=f"{offshore_unmatched} unmapped ISO3 rows; extreme severity values unflagged",
            after_metric=(
                f"Flagged {int(iqr_flags.sum())} IQR / {int(mad_flags.sum())} MAD hazard outliers; 0 real events dropped"
            ),
        )
    )

    return df, [asdict(item) for item in decisions]
