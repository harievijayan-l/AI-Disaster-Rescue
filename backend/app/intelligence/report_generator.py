"""Reproducible Markdown and JSON report generator driven exclusively by computed results."""

import json
from pathlib import Path
from typing import Any


def generate_markdown_report(summary: dict[str, Any], output_md_path: Path) -> Path:
    """Render a transparent, reproducible disaster intelligence report from computed metrics."""
    src = summary["source_provenance"]
    qual = summary["quality_checks"]
    miss = summary["missing_analysis"]
    dups = summary["duplicate_analysis"]
    outliers = summary["outlier_analysis"]
    eda = summary["eda"]
    decisions = summary["preprocessing_decisions"]

    lines: list[str] = [
        "# Disaster Intelligence & Dataset Analysis Report",
        "",
        "## 1. Source Dataset & Integrity Verification",
        "",
        f"- **Dataset:** {src['dataset_name']}",
        f"- **Source Organization:** {src['source_organization']}",
        f"- **Endpoint:** `{src['api_endpoint']}`",
        f"- **Retrieved At (UTC):** `{src['retrieved_at_utc']}`",
        f"- **Preserved Raw File:** `{src['raw_file']}`",
        f"- **Raw SHA-256 Digest:** `{src['sha256']}` (Integrity verified: `{src['integrity_verified']}`)",
        f"- **Raw Records Loaded:** `{qual['row_count']}` features across `{qual['column_count']}` extracted columns",
        f"- **Cleaned Records Retained:** `{eda['total_cleaned_rows']}` unique disaster events",
        f"- **UTC Event Window:** `{qual['date_coverage_utc']['earliest_fromdate']}` to `{qual['date_coverage_utc']['latest_todate']}`",
        "",
        "> **Source Preservation Guarantee:** All raw API GeoJSON records remain unmodified in `backend/data/raw/gdacs_disasters_raw.json`. Zero synthetic records or labels were generated.",
        "",
        "---",
        "",
        "## 2. Raw Data Quality Checks",
        "",
        "| Check Category | Observed Result |",
        "| :--- | :--- |",
        f"| Invalid / Missing Latitude | `{qual['geospatial_checks']['invalid_latitude_count']}` |",
        f"| Invalid / Missing Longitude | `{qual['geospatial_checks']['invalid_longitude_count']}` |",
        f"| Exact `(0, 0)` Null-Island Coordinates | `{qual['geospatial_checks']['null_island_0_0_count']}` |",
        f"| Geometry Types Observed | `{qual['geospatial_checks']['geometry_types']}` |",
        f"| Unexpected Hazard Codes | `{qual['domain_checks']['unexpected_event_types']}` |",
        f"| Unexpected Alert Levels | `{qual['domain_checks']['unexpected_alert_levels']}` |",
        f"| Negative Alert Scores / Severity Values | `{qual['domain_checks']['negative_alertscore_count']}` / `{qual['domain_checks']['negative_severity_value_count']}` |",
        f"| Chronological Inversions (`todate < fromdate`) | `{qual['temporal_checks']['todate_before_fromdate_count']}` |",
        f"| Constant / Empty Columns | `{[c['column'] for c in qual['constant_or_empty_columns']]}` |",
        "",
        "---",
        "",
        "## 3. Missing Value Analysis (Raw Dataset)",
        "",
        f"- **Overall Missing Cell Rate:** `{miss['overall_missing_cells_pct']}%` across `{miss['total_rows']} x {miss['total_columns']}` cells",
        f"- **Columns With Missing / Blank Values:** `{miss['columns_with_missing_count']}` of `{miss['total_columns']}`",
        "",
        "| Column | Null (`NaN`) | Blank / Sentinel | Total Missing | Missing % | Completeness Tier |",
        "| :--- | ---: | ---: | ---: | ---: | :--- |",
    ]

    for col_stat in miss["columns"]:
        if col_stat["total_missing_count"] > 0:
            lines.append(
                f"| `{col_stat['column']}` | {col_stat['null_count']} | "
                f"{col_stat['blank_or_sentinel_count']} | {col_stat['total_missing_count']} | "
                f"{col_stat['missing_pct']:.2f}% | {col_stat['completeness_tier']} |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Duplicate & Near-Duplicate Analysis",
            "",
            f"- **Total Raw Rows:** `{dups['total_rows']}`",
            f"- **Unique `(eventtype, eventid)` Business Keys:** `{dups['unique_event_keys']}`",
            f"- **Exact Full-Row Duplicates:** `{dups['exact_row_duplicates']}`",
            f"- **Business-Key Duplicates `(eventtype, eventid)`:** `{dups['event_key_duplicates']}`",
            f"- **Episode-Key Duplicates `(eventtype, eventid, episodeid)`:** `{dups['episode_key_duplicates']}`",
            f"- **Geotemporal Near-Duplicates (same hazard, day, 0.01° grid):** `{dups['near_geotemporal_duplicates']}`",
            "",
        ]
    )

    if dups["duplicate_event_groups"]:
        lines.extend(
            [
                "| Hazard | Event ID | Occurrences | Alert Levels Observed | Title |",
                "| :--- | :--- | ---: | :--- | :--- |",
            ]
        )
        for grp in dups["duplicate_event_groups"][:15]:
            lines.append(
                f"| `{grp['eventtype']}` | `{grp['eventid']}` | {grp['occurrences']} | "
                f"{', '.join(grp['alert_levels_observed'])} | {grp['name'] or 'N/A'} |"
            )
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## 5. Outlier Analysis (1.5×IQR & MAD Modified Z-Score)",
            "",
            f"*{outliers['methodology']}*",
            "",
            "| Metric / Hazard Severity | Count | Min | Median | Q3 | Max | 1.5×IQR Outliers | MAD Outliers |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for metric_name, stat in outliers["global_metrics"].items():
        if stat.get("non_null_count", 0) >= 4:
            lines.append(
                f"| `{metric_name}` (global) | {stat['non_null_count']} | {stat['min']} | "
                f"{stat['median']} | {stat['q3']} | {stat['max']} | "
                f"{stat['iqr_outlier_count']} ({stat['iqr_outlier_pct']}%) | "
                f"{stat['mad_outlier_count']} ({stat['mad_outlier_pct']}%) |"
            )

    for hazard, stat in outliers["severity_value_by_hazard"].items():
        if stat.get("non_null_count", 0) >= 4:
            lines.append(
                f"| `{hazard}` severity (`{stat['unit']}`) | {stat['non_null_count']} | {stat['min']} | "
                f"{stat['median']} | {stat['q3']} | {stat['max']} | "
                f"{stat['iqr_outlier_count']} ({stat['iqr_outlier_pct']}%) | "
                f"{stat['mad_outlier_count']} ({stat['mad_outlier_pct']}%) |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Documented Preprocessing Decisions",
            "",
            "| ID | Rule | Affected Fields | Before | After | Rationale |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )

    for dec in decisions:
        cols_str = ", ".join(f"`{c}`" for c in dec["columns_affected"][:4])
        if len(dec["columns_affected"]) > 4:
            cols_str += f" (+{len(dec['columns_affected']) - 4})"
        lines.append(
            f"| **{dec['decision_id']}** | {dec['rule_name']} | {cols_str} | "
            f"{dec['before_metric']} | {dec['after_metric']} | {dec['rationale']} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 7. Label Distribution & Exploratory Data Analysis (Cleaned Dataset)",
            "",
            (
                f"- **Severity Alert Imbalance Ratio (Majority / Minority):** `{eda['alert_class_imbalance_ratio']}x` "
                "*(reflects stratified multi-year query windows: Red 2020–2026, Orange 2024–2026, Green latest 1,000 events in 2026)*"
            ),
            "",
            "### Alert Severity Distribution",
            "",
            "| Alert Level | Unique Events | Share |",
            "| :--- | ---: | ---: |",
        ]
    )
    for row in eda["alert_level_distribution"]:
        lines.append(f"| **{row['alert_level']}** | {row['count']} | {row['percentage']:.2f}% |")

    lines.extend(
        [
            "",
            "### Hazard Type Distribution & Severity Cross-Tab",
            "",
            "| Hazard | Full Name | Total | Share | GREEN | ORANGE | RED | Unit | Spearman ρ (`severity` vs `alertscore`) |",
            "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: |",
        ]
    )
    for row in eda["event_type_distribution"]:
        code = row["event_type"]
        alerts_map = eda["hazard_by_alert_matrix"].get(code, {})
        sev_info = eda["hazard_severity_summary"].get(code, {})
        rho = sev_info.get("spearman_severity_vs_alertscore")
        rho_txt = f"{rho:.4f}" if rho is not None else "N/A"
        lines.append(
            f"| `{code}` | {row['hazard_label']} | {row['count']} | {row['percentage']:.2f}% | "
            f"{alerts_map.get('GREEN', 0)} | {alerts_map.get('ORANGE', 0)} | {alerts_map.get('RED', 0)} | "
            f"`{sev_info.get('unit', '')}` | {rho_txt} |"
        )

    lines.extend(
        [
            "",
            "### Geospatial Coverage & Top Regions",
            "",
            f"- **Latitude Span:** `{eda['coordinate_bounds']['lat_min']}°` to `{eda['coordinate_bounds']['lat_max']}°`",
            f"- **Longitude Span:** `{eda['coordinate_bounds']['lon_min']}°` to `{eda['coordinate_bounds']['lon_max']}°`",
            f"- **Hemisphere Split:** Northern={eda['hemisphere_counts']['northern']}, Southern={eda['hemisphere_counts']['southern']} | Eastern={eda['hemisphere_counts']['eastern']}, Western={eda['hemisphere_counts']['western']}",
            "",
            "| Rank | Country / Maritime Region | Unique Events |",
            "| ---: | :--- | ---: |",
        ]
    )
    for idx, item in enumerate(eda["top_affected_countries"], start=1):
        lines.append(f"| {idx} | {item['country']} | {item['count']} |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 8. Reproducible Visualizations & Artifacts",
            "",
            "- Cleaned Dataset: `backend/data/processed/gdacs_disasters_cleaned.csv`",
            "- Preprocessing Decisions Audit JSON: `backend/data/processed/preprocessing_decisions.json`",
            "- Interactive Leaflet Geospatial Map: `backend/data/reports/disaster_geospatial_map.html`",
            "- Static Visualizations (`backend/data/reports/figures/`):",
            "  - `label_distribution.png`",
            "  - `missing_values.png`",
            "  - `outlier_distributions.png`",
            "  - `temporal_and_geography.png`",
            "  - `geographical_distribution.png`",
        ]
    )

    output_md_path.parent.mkdir(parents=True, exist_ok=True)
    output_md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_md_path


def write_analysis_json(summary: dict[str, Any], output_json_path: Path) -> Path:
    """Persist structured JSON report summary for APIs and automated verification."""
    output_json_path.parent.mkdir(parents=True, exist_ok=True)
    output_json_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return output_json_path
