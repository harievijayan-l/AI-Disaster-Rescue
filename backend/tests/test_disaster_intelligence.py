import json
from pathlib import Path

import pandas as pd

from app.intelligence.dataset_fetcher import (
    RAW_DATASET_PATH,
    RAW_MANIFEST_PATH,
    compute_sha256,
    verify_raw_integrity,
)
from app.intelligence.duplicate_analysis import analyze_duplicates
from app.intelligence.eda import analyze_exploratory_data
from app.intelligence.loader import load_raw_gdacs_dataframe
from app.intelligence.missing_analysis import analyze_missing_values
from app.intelligence.outlier_analysis import analyze_outliers
from app.intelligence.preprocessing import preprocess_gdacs_dataframe
from app.intelligence.quality_checks import run_data_quality_checks
from app.intelligence.run_analysis import run_disaster_intelligence_pipeline


def test_raw_source_snapshot_is_preserved_and_integrity_verified() -> None:
    status = verify_raw_integrity(RAW_DATASET_PATH, RAW_MANIFEST_PATH)
    assert status.integrity_verified is True
    assert status.sha256 == status.expected_sha256
    assert status.feature_count == 1831


def test_raw_loader_and_quality_missing_duplicate_outlier_modules() -> None:
    raw_df, integrity, _manifest = load_raw_gdacs_dataframe()
    assert integrity.integrity_verified is True
    assert len(raw_df) == 1831

    quality = run_data_quality_checks(raw_df)
    assert quality["geospatial_checks"]["invalid_latitude_count"] == 0
    assert quality["geospatial_checks"]["invalid_longitude_count"] == 0
    assert quality["domain_checks"]["unexpected_event_types"] == []
    assert quality["domain_checks"]["unexpected_alert_levels"] == []

    missing = analyze_missing_values(raw_df)
    missing_by_col = {c["column"]: c for c in missing["columns"]}
    assert missing_by_col["sourceid"]["missing_pct"] == 100.0
    assert missing_by_col["glide"]["total_missing_count"] > 0
    assert missing_by_col["iso3"]["total_missing_count"] > 0

    dups = analyze_duplicates(raw_df)
    assert dups["total_rows"] == 1831
    assert dups["unique_event_keys"] == 1815
    assert dups["event_key_duplicates"] == 16

    outliers = analyze_outliers(raw_df)
    assert set(outliers["severity_value_by_hazard"].keys()) == {"EQ", "TC", "FL", "WF", "VO", "DR"}
    assert outliers["severity_value_by_hazard"]["EQ"]["unit"] == "M"
    assert outliers["severity_value_by_hazard"]["TC"]["unit"] == "km/h"
    assert outliers["severity_value_by_hazard"]["EQ"]["iqr_outlier_count"] > 0


def test_quality_and_outlier_detectors_flag_known_anomalies() -> None:
    synthetic_test_df = pd.DataFrame(
        [
            {
                "raw_index": 0,
                "eventid": "1",
                "episodeid": "1",
                "eventtype": "EQ",
                "alertlevel": "Green",
                "alertscore": 1.0,
                "severity_value": 5.0,
                "severity_unit": "M",
                "latitude": 120.0,  # invalid lat
                "longitude": -70.0,
                "fromdate": "2026-05-02T00:00:00Z",
                "todate": "2026-05-01T00:00:00Z",  # inverted chronology
                "datemodified": "2026-05-02T00:00:00Z",
                "geometry_type": "Point",
                "affected_countries_count": 1,
            },
            {
                "raw_index": 1,
                "eventid": "2",
                "episodeid": "1",
                "eventtype": "EQ",
                "alertlevel": "Green",
                "alertscore": 1.0,
                "severity_value": 5.1,
                "severity_unit": "M",
                "latitude": 0.0,
                "longitude": 0.0,  # null-island sentinel
                "fromdate": "2026-05-01T00:00:00Z",
                "todate": "2026-05-02T00:00:00Z",
                "datemodified": "2026-05-02T00:00:00Z",
                "geometry_type": "Point",
                "affected_countries_count": 1,
            },
        ]
    )
    qc = run_data_quality_checks(synthetic_test_df)
    assert qc["geospatial_checks"]["invalid_latitude_count"] == 1
    assert qc["geospatial_checks"]["null_island_0_0_count"] == 1
    assert qc["temporal_checks"]["todate_before_fromdate_count"] == 1


def test_preprocessing_eda_and_reproducible_report_preserve_raw_source(tmp_path: Path) -> None:
    raw_sha_before = compute_sha256(RAW_DATASET_PATH)

    raw_df, _integrity, _manifest = load_raw_gdacs_dataframe()
    cleaned_df, decisions = preprocess_gdacs_dataframe(raw_df)
    assert len(cleaned_df) == 1815
    assert "sourceid" not in cleaned_df.columns
    assert len(decisions) == 6

    eda = analyze_exploratory_data(cleaned_df)
    assert eda["total_cleaned_rows"] == 1815
    assert sum(row["count"] for row in eda["alert_level_distribution"]) == 1815
    assert sum(row["count"] for row in eda["event_type_distribution"]) == 1815

    # Run complete pipeline into isolated tmp_path twice to prove reproducibility & non-mutation
    run_1 = run_disaster_intelligence_pipeline(
        processed_dir=tmp_path / "run1_processed",
        reports_dir=tmp_path / "run1_reports",
        refresh_raw=False,
    )
    run_2 = run_disaster_intelligence_pipeline(
        processed_dir=tmp_path / "run2_processed",
        reports_dir=tmp_path / "run2_reports",
        refresh_raw=False,
    )

    assert compute_sha256(RAW_DATASET_PATH) == raw_sha_before
    assert run_1["eda"]["alert_level_distribution"] == run_2["eda"]["alert_level_distribution"]
    assert run_1["eda"]["event_type_distribution"] == run_2["eda"]["event_type_distribution"]

    report_md = Path(run_1["artifacts"]["report_markdown"])
    report_json = Path(run_1["artifacts"]["report_json"])
    map_html = Path(run_1["artifacts"]["geospatial_map_html"])
    cleaned_csv = Path(run_1["artifacts"]["cleaned_csv"])
    decisions_json = Path(run_1["artifacts"]["preprocessing_decisions_json"])

    assert report_md.exists() and "GDACS Global Disaster Alert" in report_md.read_text(encoding="utf-8")
    assert report_json.exists() and json.loads(report_json.read_text(encoding="utf-8"))["eda"]["total_cleaned_rows"] == 1815
    assert map_html.exists() and "L.circleMarker" in map_html.read_text(encoding="utf-8")
    assert cleaned_csv.exists() and cleaned_csv.stat().st_size > 100_000
    assert decisions_json.exists()

    figure_paths = [Path(p) for p in run_1["artifacts"]["figures"]]
    assert len(figure_paths) == 5
    assert all(p.exists() and p.stat().st_size > 5_000 for p in figure_paths)
