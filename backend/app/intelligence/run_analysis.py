"""Reproducible Disaster Intelligence pipeline entrypoint."""

import argparse
import json
from pathlib import Path
from typing import Any

from app.intelligence.dataset_fetcher import (
    DATA_DIR,
    RAW_DATASET_PATH,
    RAW_MANIFEST_PATH,
    fetch_and_preserve_raw_dataset,
)
from app.intelligence.duplicate_analysis import analyze_duplicates
from app.intelligence.eda import analyze_exploratory_data
from app.intelligence.loader import load_raw_gdacs_dataframe
from app.intelligence.missing_analysis import analyze_missing_values
from app.intelligence.outlier_analysis import analyze_outliers
from app.intelligence.preprocessing import preprocess_gdacs_dataframe
from app.intelligence.quality_checks import run_data_quality_checks
from app.intelligence.report_generator import generate_markdown_report, write_analysis_json
from app.intelligence.visualization import (
    generate_eda_charts,
    generate_interactive_geospatial_map,
)


def run_disaster_intelligence_pipeline(
    *,
    dataset_path: Path = RAW_DATASET_PATH,
    manifest_path: Path = RAW_MANIFEST_PATH,
    processed_dir: Path = DATA_DIR / "processed",
    reports_dir: Path = DATA_DIR / "reports",
    refresh_raw: bool = False,
) -> dict[str, Any]:
    """Execute the complete reproducible Disaster Intelligence analysis workflow."""
    if refresh_raw or not (dataset_path.exists() and manifest_path.exists()):
        fetch_and_preserve_raw_dataset(
            dataset_path=dataset_path,
            manifest_path=manifest_path,
            overwrite=refresh_raw,
        )

    raw_df, integrity, manifest = load_raw_gdacs_dataframe(
        dataset_path=dataset_path,
        manifest_path=manifest_path,
    )

    quality_checks = run_data_quality_checks(raw_df)
    missing_summary = analyze_missing_values(raw_df)
    duplicate_summary = analyze_duplicates(raw_df)
    outlier_summary = analyze_outliers(raw_df)

    cleaned_df, decisions = preprocess_gdacs_dataframe(raw_df)
    eda_summary = analyze_exploratory_data(cleaned_df)

    processed_dir.mkdir(parents=True, exist_ok=True)
    cleaned_csv_path = processed_dir / "gdacs_disasters_cleaned.csv"
    decisions_json_path = processed_dir / "preprocessing_decisions.json"
    cleaned_df.to_csv(cleaned_csv_path, index=False, encoding="utf-8")
    decisions_json_path.write_text(
        json.dumps(decisions, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    figures_dir = reports_dir / "figures"
    chart_paths = generate_eda_charts(
        raw_df=raw_df,
        cleaned_df=cleaned_df,
        missing_summary=missing_summary,
        figures_dir=figures_dir,
    )
    map_html_path = generate_interactive_geospatial_map(
        cleaned_df=cleaned_df,
        output_html_path=reports_dir / "disaster_geospatial_map.html",
    )

    summary_payload: dict[str, Any] = {
        "source_provenance": {
            "dataset_name": manifest.get("dataset_name"),
            "source_organization": manifest.get("source_organization"),
            "api_endpoint": manifest.get("api_endpoint"),
            "retrieved_at_utc": manifest.get("retrieved_at_utc"),
            "raw_file": str(integrity.dataset_path),
            "sha256": integrity.sha256,
            "integrity_verified": integrity.integrity_verified,
            "total_raw_features": integrity.feature_count,
        },
        "quality_checks": quality_checks,
        "missing_analysis": missing_summary,
        "duplicate_analysis": duplicate_summary,
        "outlier_analysis": outlier_summary,
        "preprocessing_decisions": decisions,
        "eda": eda_summary,
        "artifacts": {
            "cleaned_csv": str(cleaned_csv_path),
            "preprocessing_decisions_json": str(decisions_json_path),
            "geospatial_map_html": str(map_html_path),
            "figures": [str(path) for path in chart_paths],
        },
    }

    report_md_path = generate_markdown_report(
        summary_payload,
        reports_dir / "disaster_intelligence_report.md",
    )
    report_json_path = write_analysis_json(
        summary_payload,
        reports_dir / "analysis_report.json",
    )
    summary_payload["artifacts"]["report_markdown"] = str(report_md_path)
    summary_payload["artifacts"]["report_json"] = str(report_json_path)
    return summary_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible GDACS Disaster Intelligence pipeline.")
    parser.add_argument(
        "--refresh-raw",
        action="store_true",
        help="Re-download raw snapshot from GDACS API (default uses preserved immutable snapshot).",
    )
    args = parser.parse_args()
    result = run_disaster_intelligence_pipeline(refresh_raw=args.refresh_raw)
    print(
        f"Pipeline completed: raw={result['quality_checks']['row_count']}, "
        f"cleaned={result['eda']['total_cleaned_rows']}, "
        f"report={result['artifacts']['report_markdown']}"
    )


if __name__ == "__main__":
    main()
