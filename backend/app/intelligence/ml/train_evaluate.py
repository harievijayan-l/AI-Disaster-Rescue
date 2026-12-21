"""Reproducible training, cross-validation, evaluation, and artifact persistence entrypoint."""

from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline

from app.intelligence.dataset_fetcher import (
    DATA_DIR,
    RAW_DATASET_PATH,
    RAW_MANIFEST_PATH,
    verify_raw_integrity,
)
from app.intelligence.ml.features import (
    ALL_MODEL_FEATURES,
    CLASS_ORDER,
    EXCLUDED_LEAKAGE_AUDIT,
    TARGET_COLUMN,
)
from app.intelligence.ml.pipeline import (
    RANDOM_STATE,
    build_candidate_models,
    build_preprocessor,
    create_stratified_splits,
)
from app.intelligence.ml.report import (
    render_ml_evaluation_figures,
    write_ml_evaluation_report,
)

CLEANED_DATASET_PATH = DATA_DIR / "processed" / "gdacs_disasters_cleaned.csv"
DEFAULT_MODELS_DIR = DATA_DIR / "models"
DEFAULT_ML_REPORTS_DIR = DATA_DIR / "reports" / "ml"


def _compute_classification_metrics(
    *,
    y_true: pd.Series,
    y_pred: np.ndarray,
    y_proba: np.ndarray | None,
    model_classes: list[str],
) -> dict[str, Any]:
    """Compute exact accuracy, precision, recall, F1, ROC-AUC, and confusion matrix."""
    p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASS_ORDER, average="macro", zero_division=0
    )
    p_weighted, r_weighted, f1_weighted, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASS_ORDER, average="weighted", zero_division=0
    )
    p_cls, r_cls, f1_cls, sup_cls = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASS_ORDER, average=None, zero_division=0
    )

    per_class = {
        cls_name: {
            "precision": round(float(p_cls[i]), 4),
            "recall": round(float(r_cls[i]), 4),
            "f1_score": round(float(f1_cls[i]), 4),
            "support": int(sup_cls[i]),
        }
        for i, cls_name in enumerate(CLASS_ORDER)
    }

    cm = confusion_matrix(y_true, y_pred, labels=CLASS_ORDER).tolist()

    macro_auc = None
    if y_proba is not None and len(model_classes) == len(CLASS_ORDER):
        class_pos = [model_classes.index(c) for c in CLASS_ORDER]
        aligned_proba = y_proba[:, class_pos]
        try:
            macro_auc = round(
                float(
                    roc_auc_score(
                        y_true,
                        aligned_proba,
                        labels=CLASS_ORDER,
                        multi_class="ovr",
                        average="macro",
                    )
                ),
                4,
            )
        except ValueError:
            macro_auc = None

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(p_macro), 4),
        "macro_recall": round(float(r_macro), 4),
        "macro_f1": round(float(f1_macro), 4),
        "weighted_precision": round(float(p_weighted), 4),
        "weighted_recall": round(float(r_weighted), 4),
        "weighted_f1": round(float(f1_weighted), 4),
        "macro_roc_auc_ovr": macro_auc,
        "per_class": per_class,
        "confusion_matrix": cm,
    }


def _extract_top_features(fitted_pipeline: Pipeline, top_n: int = 15) -> list[dict[str, Any]]:
    """Extract normalized relative feature importances from tree or linear estimators."""
    pre = fitted_pipeline.named_steps["preprocessor"]
    clf = fitted_pipeline.named_steps["classifier"]
    names = list(pre.get_feature_names_out())

    if hasattr(clf, "feature_importances_"):
        scores = np.asarray(clf.feature_importances_, dtype=float)
    elif hasattr(clf, "coef_"):
        scores = np.mean(np.abs(np.asarray(clf.coef_, dtype=float)), axis=0)
    else:
        return []

    pairs = sorted(zip(names, scores), key=lambda item: -item[1])[:top_n]
    return [
        {"feature": name, "importance": round(float(val), 5)}
        for name, val in pairs
    ]


def train_and_evaluate_emergency_models(
    *,
    cleaned_csv_path: Path = CLEANED_DATASET_PATH,
    raw_dataset_path: Path = RAW_DATASET_PATH,
    raw_manifest_path: Path = RAW_MANIFEST_PATH,
    models_dir: Path = DEFAULT_MODELS_DIR,
    reports_dir: Path = DEFAULT_ML_REPORTS_DIR,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Execute full leak-free training, CV, validation selection, test evaluation, and saving."""
    integrity = verify_raw_integrity(raw_dataset_path, raw_manifest_path)
    if not integrity.integrity_verified:
        raise RuntimeError("Raw GDACS snapshot checksum mismatch; aborting ML training.")
    manifest = json.loads(raw_manifest_path.read_text(encoding="utf-8"))

    cleaned_df = pd.read_csv(cleaned_csv_path)
    splits = create_stratified_splits(cleaned_df, random_state=random_state)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=random_state)
    scoring = {
        "accuracy": "accuracy",
        "precision_macro": "precision_macro",
        "recall_macro": "recall_macro",
        "f1_macro": "f1_macro",
        "f1_weighted": "f1_weighted",
    }

    candidates = build_candidate_models(random_state=random_state)
    model_results: dict[str, dict[str, Any]] = {}

    for model_name, estimator in candidates.items():
        # 5-fold stratified CV on train_val with preprocessor refitted inside every fold
        cv_pipe = Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                ("classifier", clone(estimator)),
            ]
        )
        cv_scores = cross_validate(
            cv_pipe,
            splits.X_train_val,
            splits.y_train_val,
            cv=cv,
            scoring=scoring,
            n_jobs=1,
            return_train_score=False,
        )

        # Fit strictly on train (60%) and evaluate on validation (20%)
        val_pipe = Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                ("classifier", clone(estimator)),
            ]
        )
        val_pipe.fit(splits.X_train, splits.y_train)
        val_pred = val_pipe.predict(splits.X_val)
        val_proba = val_pipe.predict_proba(splits.X_val) if hasattr(val_pipe, "predict_proba") else None
        val_metrics = _compute_classification_metrics(
            y_true=splits.y_val,
            y_pred=val_pred,
            y_proba=val_proba,
            model_classes=[str(c) for c in val_pipe.classes_],
        )

        model_results[model_name] = {
            "validation_metrics": val_metrics,
            "cv_metrics": {
                "n_splits": 5,
                "accuracy_mean": round(float(np.mean(cv_scores["test_accuracy"])), 4),
                "accuracy_std": round(float(np.std(cv_scores["test_accuracy"], ddof=1)), 4),
                "precision_macro_mean": round(float(np.mean(cv_scores["test_precision_macro"])), 4),
                "recall_macro_mean": round(float(np.mean(cv_scores["test_recall_macro"])), 4),
                "f1_macro_mean": round(float(np.mean(cv_scores["test_f1_macro"])), 4),
                "f1_macro_std": round(float(np.std(cv_scores["test_f1_macro"], ddof=1)), 4),
                "f1_weighted_mean": round(float(np.mean(cv_scores["test_f1_weighted"])), 4),
                "f1_weighted_std": round(float(np.std(cv_scores["test_f1_weighted"], ddof=1)), 4),
                "fold_f1_macro": [round(float(v), 4) for v in cv_scores["test_f1_macro"]],
            },
        }

    # Select winning model strictly by validation Macro F1 (tie-break: 5-fold CV Macro F1)
    selected_model_name = max(
        model_results.keys(),
        key=lambda name: (
            model_results[name]["validation_metrics"]["macro_f1"],
            model_results[name]["cv_metrics"]["f1_macro_mean"],
        ),
    )

    # Fit final selected preprocessor + classifier on train_val (80%) and test ONCE on held-out test (20%)
    final_preprocessor = build_preprocessor()
    final_classifier = clone(candidates[selected_model_name])
    full_pipeline = Pipeline(
        steps=[
            ("preprocessor", final_preprocessor),
            ("classifier", final_classifier),
        ]
    )
    full_pipeline.fit(splits.X_train_val, splits.y_train_val)

    test_pred = full_pipeline.predict(splits.X_test)
    test_proba = full_pipeline.predict_proba(splits.X_test) if hasattr(full_pipeline, "predict_proba") else None
    test_metrics = _compute_classification_metrics(
        y_true=splits.y_test,
        y_pred=test_pred,
        y_proba=test_proba,
        model_classes=[str(c) for c in full_pipeline.classes_],
    )
    top_features = _extract_top_features(full_pipeline, top_n=15)

    # Persist preprocessor, estimator, unified pipeline, and metadata JSON
    models_dir.mkdir(parents=True, exist_ok=True)
    preprocessor_path = models_dir / "preprocessor.joblib"
    model_path = models_dir / "selected_model.joblib"
    pipeline_path = models_dir / "full_pipeline.joblib"
    metadata_path = models_dir / "model_metadata.json"

    joblib.dump(full_pipeline.named_steps["preprocessor"], preprocessor_path)
    joblib.dump(full_pipeline.named_steps["classifier"], model_path)
    joblib.dump(full_pipeline, pipeline_path)

    total_rows = len(splits.X_train) + len(splits.X_val) + len(splits.X_test)

    def _split_info(y_series: pd.Series) -> dict[str, Any]:
        counts = {cls_name: int((y_series == cls_name).sum()) for cls_name in CLASS_ORDER}
        return {
            "rows": int(len(y_series)),
            "percentage": round((len(y_series) / total_rows) * 100.0, 2),
            "class_counts": counts,
        }

    summary: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "python_version": platform.python_version(),
            "sklearn_version": sklearn.__version__,
            "pandas_version": pd.__version__,
            "numpy_version": np.__version__,
            "random_state": random_state,
        },
        "dataset_source": {
            "dataset_name": manifest.get("dataset_name"),
            "source_organization": manifest.get("source_organization"),
            "raw_dataset_path": str(raw_dataset_path),
            "raw_sha256": integrity.sha256,
            "cleaned_dataset_path": str(cleaned_csv_path),
            "cleaned_row_count": int(total_rows),
        },
        "target_column": TARGET_COLUMN,
        "class_order": CLASS_ORDER,
        "model_features": ALL_MODEL_FEATURES,
        "excluded_leakage_audit": EXCLUDED_LEAKAGE_AUDIT,
        "splits": {
            "train": _split_info(splits.y_train),
            "validation": _split_info(splits.y_val),
            "test": _split_info(splits.y_test),
        },
        "model_comparison": model_results,
        "selected_model_name": selected_model_name,
        "held_out_test_metrics": test_metrics,
        "top_features": top_features,
        "validation_status": "OFFLINE_EVALUATED_PENDING_INDEPENDENT_FIELD_TESTING",
        "artifacts": {
            "preprocessor_joblib": str(preprocessor_path),
            "selected_model_joblib": str(model_path),
            "full_pipeline_joblib": str(pipeline_path),
            "metadata_json": str(metadata_path),
        },
    }

    figures = render_ml_evaluation_figures(
        model_results=model_results,
        selected_model_name=selected_model_name,
        test_metrics=test_metrics,
        feature_importance_top=top_features,
        figures_dir=reports_dir / "figures",
    )
    summary["artifacts"]["figures"] = [str(p) for p in figures]

    report_md, report_json = write_ml_evaluation_report(
        summary=summary,
        output_md_path=reports_dir / "ml_evaluation_report.md",
        output_json_path=reports_dir / "ml_evaluation_metrics.json",
    )
    summary["artifacts"]["report_markdown"] = str(report_md)
    summary["artifacts"]["report_json"] = str(report_json)

    metadata_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> None:
    result = train_and_evaluate_emergency_models()
    tm = result["held_out_test_metrics"]
    print(
        f"Selected: {result['selected_model_name']} | "
        f"Test Acc={tm['accuracy']:.4f}, MacroF1={tm['macro_f1']:.4f}, "
        f"WeightedF1={tm['weighted_f1']:.4f} | "
        f"Report={result['artifacts']['report_markdown']}"
    )


if __name__ == "__main__":
    main()
