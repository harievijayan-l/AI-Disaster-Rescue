import json
from pathlib import Path

import joblib
import pandas as pd

from app.intelligence.dataset_fetcher import RAW_DATASET_PATH, compute_sha256
from app.intelligence.ml.features import (
    ALL_MODEL_FEATURES,
    CLASS_ORDER,
    TARGET_COLUMN,
    build_feature_matrix,
    compute_priority_score,
)
from app.intelligence.ml.pipeline import create_stratified_splits
from app.intelligence.ml.predict import predict_emergency_priority
from app.intelligence.ml.train_evaluate import (
    CLEANED_DATASET_PATH,
    DEFAULT_MODELS_DIR,
    train_and_evaluate_emergency_models,
)

FORBIDDEN_LEAKAGE_COLUMNS = {
    "alertscore",
    "episodealertlevel",
    "episodealertscore",
    "severity_text",
    "glide",
    "has_glide_code",
    "eventname",
    "has_named_event",
    "event_year",
    "event_month",
    "fromdate",
    "todate",
    "datemodified",
    "duration_hours",
    "is_severity_outlier_iqr",
    "is_severity_outlier_mad",
    "eventid",
    "episodeid",
    "iscurrent",
    "report_url",
    "name",
    "description",
}


def test_feature_matrix_excludes_all_leakage_columns() -> None:
    cleaned_df = pd.read_csv(CLEANED_DATASET_PATH)
    X = build_feature_matrix(cleaned_df)
    assert list(X.columns) == ALL_MODEL_FEATURES
    assert FORBIDDEN_LEAKAGE_COLUMNS.isdisjoint(set(X.columns))
    assert TARGET_COLUMN not in X.columns
    assert X["eq_depth_km"].notna().sum() > 0


def test_stratified_splits_are_disjoint_and_preserve_all_classes() -> None:
    cleaned_df = pd.read_csv(CLEANED_DATASET_PATH)
    splits = create_stratified_splits(cleaned_df, random_state=42)

    train_ids = splits.split_event_ids["train"]
    val_ids = splits.split_event_ids["val"]
    test_ids = splits.split_event_ids["test"]
    assert train_ids.isdisjoint(val_ids)
    assert train_ids.isdisjoint(test_ids)
    assert val_ids.isdisjoint(test_ids)

    total = len(splits.X_train) + len(splits.X_val) + len(splits.X_test)
    assert total == len(cleaned_df)
    assert abs(len(splits.X_train) / total - 0.60) < 0.01
    assert abs(len(splits.X_val) / total - 0.20) < 0.01
    assert abs(len(splits.X_test) / total - 0.20) < 0.01

    for y_part in (splits.y_train, splits.y_val, splits.y_test):
        assert set(y_part.unique()) == set(CLASS_ORDER)


def test_training_persistence_evaluation_and_inference_reproducibility(tmp_path: Path) -> None:
    raw_sha_before = compute_sha256(RAW_DATASET_PATH)

    summary = train_and_evaluate_emergency_models(
        models_dir=tmp_path / "models",
        reports_dir=tmp_path / "reports",
        random_state=42,
    )

    assert compute_sha256(RAW_DATASET_PATH) == raw_sha_before
    assert set(summary["model_comparison"].keys()) == {
        "Logistic Regression",
        "Decision Tree",
        "Random Forest",
    }
    assert summary["selected_model_name"] in summary["model_comparison"]
    assert summary["validation_status"] == "OFFLINE_EVALUATED_PENDING_INDEPENDENT_FIELD_TESTING"

    # Verify saved preprocessor, estimator, unified pipeline, and metadata
    pre_path = Path(summary["artifacts"]["preprocessor_joblib"])
    model_path = Path(summary["artifacts"]["selected_model_joblib"])
    pipe_path = Path(summary["artifacts"]["full_pipeline_joblib"])
    meta_path = Path(summary["artifacts"]["metadata_json"])
    assert pre_path.exists() and model_path.exists() and pipe_path.exists() and meta_path.exists()

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["held_out_test_metrics"]["accuracy"] == summary["held_out_test_metrics"]["accuracy"]
    cm = summary["held_out_test_metrics"]["confusion_matrix"]
    assert sum(sum(row) for row in cm) == summary["splits"]["test"]["rows"]

    # Verify reports and figures
    assert Path(summary["artifacts"]["report_markdown"]).exists()
    assert Path(summary["artifacts"]["report_json"]).exists()
    figs = [Path(p) for p in summary["artifacts"]["figures"]]
    assert len(figs) == 3
    assert all(p.exists() and p.stat().st_size > 5_000 for p in figs)

    # Verify saved model + preprocessor inference on unseen event payloads
    sample_prediction = predict_emergency_priority(
        {
            "eventtype": "EQ",
            "source": "NEIC",
            "iso3": "JPN",
            "latitude": 38.3,
            "longitude": 142.4,
            "affected_countries_count": 1,
            "severity_value": 7.1,
            "eq_depth_km": 15.0,
        },
        models_dir=tmp_path / "models",
    )
    assert sample_prediction["predicted_alert_level"] in CLASS_ORDER
    assert abs(sum(sample_prediction["probabilities"].values()) - 1.0) < 0.02
    assert 0.0 <= sample_prediction["priority_score"] <= 100.0

    # Verify composite priority score bounds
    assert compute_priority_score({"GREEN": 1.0, "ORANGE": 0.0, "RED": 0.0}) == 15.0
    assert compute_priority_score({"GREEN": 0.0, "ORANGE": 0.0, "RED": 1.0}) == 100.0

    # Confirm default repo persisted artifacts also load cleanly
    if (DEFAULT_MODELS_DIR / "preprocessor.joblib").exists():
        loaded_pre = joblib.load(DEFAULT_MODELS_DIR / "preprocessor.joblib")
        loaded_clf = joblib.load(DEFAULT_MODELS_DIR / "selected_model.joblib")
        assert loaded_pre is not None and loaded_clf is not None
