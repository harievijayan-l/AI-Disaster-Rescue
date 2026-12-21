"""Inference helper loading the persisted preprocessing pipeline and selected classifier."""

from pathlib import Path
from typing import Any

import joblib

from app.intelligence.ml.features import (
    CLASS_ORDER,
    build_single_event_features,
    compute_priority_score,
)
from app.intelligence.ml.train_evaluate import DEFAULT_MODELS_DIR


def predict_emergency_priority(
    event_payload: dict[str, Any],
    *,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> dict[str, Any]:
    """Predict alert severity tier and composite 0-100 priority score from saved artifacts."""
    preprocessor_path = models_dir / "preprocessor.joblib"
    model_path = models_dir / "selected_model.joblib"

    if not preprocessor_path.exists() or not model_path.exists():
        raise FileNotFoundError(
            f"Saved ML artifacts not found in {models_dir}; run train_evaluate.py first."
        )

    preprocessor = joblib.load(preprocessor_path)
    classifier = joblib.load(model_path)

    X_row = build_single_event_features(event_payload)
    X_transformed = preprocessor.transform(X_row)

    predicted_label = str(classifier.predict(X_transformed)[0])
    probabilities: dict[str, float] = {}
    if hasattr(classifier, "predict_proba"):
        raw_probs = classifier.predict_proba(X_transformed)[0]
        class_labels = [str(c) for c in classifier.classes_]
        for cls_name in CLASS_ORDER:
            probabilities[cls_name] = (
                round(float(raw_probs[class_labels.index(cls_name)]), 4)
                if cls_name in class_labels
                else 0.0
            )
    else:
        for cls_name in CLASS_ORDER:
            probabilities[cls_name] = 1.0 if cls_name == predicted_label else 0.0

    priority_score = compute_priority_score(probabilities)
    return {
        "predicted_alert_level": predicted_label,
        "probabilities": probabilities,
        "priority_score": priority_score,
        "note": "Offline-evaluated model estimate; not a substitute for officer verification.",
    }
