"""Exploratory data analysis: label distributions, summary statistics, correlations, geography."""

from typing import Any

import pandas as pd


def analyze_exploratory_data(df: pd.DataFrame) -> dict[str, Any]:
    """Compute label distributions, numeric summaries, correlations, temporal & regional patterns."""
    total_rows = int(len(df))
    if total_rows == 0:
        return {"total_cleaned_rows": 0}

    # 1. Alert severity label distribution
    alert_counts = df["alertlevel"].value_counts()
    alert_dist = [
        {
            "alert_level": str(level),
            "count": int(cnt),
            "percentage": round((int(cnt) / total_rows) * 100.0, 2),
        }
        for level, cnt in alert_counts.items()
    ]
    imbalance_ratio = (
        round(float(alert_counts.max()) / float(alert_counts.min()), 2)
        if len(alert_counts) >= 2 and alert_counts.min() > 0
        else 1.0
    )

    # 2. Hazard eventtype label distribution
    hazard_counts = df["eventtype"].value_counts()
    hazard_dist = []
    for code, cnt in hazard_counts.items():
        label = str(df.loc[df["eventtype"] == code, "hazard_label"].iloc[0])
        hazard_dist.append(
            {
                "event_type": str(code),
                "hazard_label": label,
                "count": int(cnt),
                "percentage": round((int(cnt) / total_rows) * 100.0, 2),
            }
        )

    # 3. Cross-tabulation: eventtype x alertlevel
    ctab = pd.crosstab(df["eventtype"], df["alertlevel"])
    hazard_by_alert = {
        str(hazard): {str(col): int(ctab.loc[hazard, col]) for col in ctab.columns}
        for hazard in ctab.index
    }

    # 4. Numerical descriptive statistics
    numeric_cols = [
        c
        for c in ("alertscore", "episodealertscore", "duration_hours", "affected_countries_count")
        if c in df.columns
    ]
    numeric_summary: dict[str, dict[str, Any]] = {}
    for col in numeric_cols:
        clean = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(clean) == 0:
            continue
        numeric_summary[col] = {
            "count": int(len(clean)),
            "mean": round(float(clean.mean()), 4),
            "std": round(float(clean.std(ddof=1)), 4) if len(clean) > 1 else 0.0,
            "min": round(float(clean.min()), 4),
            "q25": round(float(clean.quantile(0.25)), 4),
            "median": round(float(clean.median()), 4),
            "q75": round(float(clean.quantile(0.75)), 4),
            "max": round(float(clean.max()), 4),
            "skewness": round(float(clean.skew()), 4) if len(clean) > 2 else 0.0,
        }

    # 5. Stratified severity statistics & correlations per hazard type
    hazard_severity_stats: dict[str, dict[str, Any]] = {}
    for hazard, grp in df.groupby("eventtype", dropna=False):
        sev = pd.to_numeric(grp["severity_value"], errors="coerce")
        valid_pair = grp[["alertscore", "severity_value"]].dropna()
        spearman_rho = None
        if len(valid_pair) >= 5 and valid_pair["severity_value"].nunique() > 1 and valid_pair["alertscore"].nunique() > 1:
            spearman_rho = round(float(valid_pair["alertscore"].corr(valid_pair["severity_value"], method="spearman")), 4)
        unit = str(grp["severity_unit"].dropna().iloc[0]) if grp["severity_unit"].dropna().any() else "unlabeled"
        hazard_severity_stats[str(hazard)] = {
            "count": int(len(grp)),
            "unit": unit,
            "severity_mean": round(float(sev.mean()), 3) if sev.notna().any() else None,
            "severity_median": round(float(sev.median()), 3) if sev.notna().any() else None,
            "severity_max": round(float(sev.max()), 3) if sev.notna().any() else None,
            "alertscore_mean": round(float(grp["alertscore"].mean()), 3),
            "spearman_severity_vs_alertscore": spearman_rho,
        }

    # 6. Monthly trend breakdown
    monthly_counts = (
        df.dropna(subset=["event_month"])
        .groupby(["event_month", "alertlevel"])
        .size()
        .unstack(fill_value=0)
        .sort_index()
    )
    monthly_trend = [
        {
            "month": str(month),
            "total": int(monthly_counts.loc[month].sum()),
            "by_alert": {str(col): int(monthly_counts.loc[month, col]) for col in monthly_counts.columns},
        }
        for month in monthly_counts.index
    ]

    # 7. Geographic distribution & top affected countries/territories
    top_countries = [
        {"country": str(name), "count": int(cnt)}
        for name, cnt in df["country_clean"].value_counts().head(12).items()
    ]
    hemispheres = {
        "northern": int((df["latitude"] >= 0).sum()),
        "southern": int((df["latitude"] < 0).sum()),
        "eastern": int((df["longitude"] >= 0).sum()),
        "western": int((df["longitude"] < 0).sum()),
    }

    return {
        "total_cleaned_rows": total_rows,
        "alert_level_distribution": alert_dist,
        "alert_class_imbalance_ratio": imbalance_ratio,
        "event_type_distribution": hazard_dist,
        "hazard_by_alert_matrix": hazard_by_alert,
        "numeric_summary": numeric_summary,
        "hazard_severity_summary": hazard_severity_stats,
        "monthly_trend": monthly_trend,
        "top_affected_countries": top_countries,
        "hemisphere_counts": hemispheres,
        "coordinate_bounds": {
            "lat_min": round(float(df["latitude"].min()), 4),
            "lat_max": round(float(df["latitude"].max()), 4),
            "lon_min": round(float(df["longitude"].min()), 4),
            "lon_max": round(float(df["longitude"].max()), 4),
        },
    }
