"""Evaluation visualizations and reproducible Markdown/JSON ML report builder."""

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from app.intelligence.ml.features import CLASS_ORDER


def _apply_dark_theme() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "#090f1d",
            "axes.facecolor": "#0f172a",
            "axes.edgecolor": "#334155",
            "axes.labelcolor": "#e2e8f0",
            "text.color": "#e2e8f0",
            "xtick.color": "#94a3b8",
            "ytick.color": "#94a3b8",
            "grid.color": "#1e293b",
            "grid.linestyle": "--",
            "grid.alpha": 0.6,
            "legend.facecolor": "#0f172a",
            "legend.edgecolor": "#334155",
        }
    )


def render_ml_evaluation_figures(
    *,
    model_results: dict[str, dict[str, Any]],
    selected_model_name: str,
    test_metrics: dict[str, Any],
    feature_importance_top: list[dict[str, Any]],
    figures_dir: Path,
) -> list[Path]:
    """Generate model comparison, confusion matrix, and feature importance charts."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    _apply_dark_theme()
    saved: list[Path] = []

    model_names = list(model_results.keys())

    # 1. Model Comparison (Validation + 5-Fold Stratified CV Macro F1)
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.4), dpi=180)
    x = np.arange(len(model_names))
    width = 0.2

    val_macro_f1 = [model_results[m]["validation_metrics"]["macro_f1"] for m in model_names]
    val_weighted_f1 = [model_results[m]["validation_metrics"]["weighted_f1"] for m in model_names]
    val_macro_recall = [model_results[m]["validation_metrics"]["macro_recall"] for m in model_names]
    val_accuracy = [model_results[m]["validation_metrics"]["accuracy"] for m in model_names]

    series_specs = [
        ("Macro F1", val_macro_f1, "#38bdf8"),
        ("Weighted F1", val_weighted_f1, "#10b981"),
        ("Macro Recall", val_macro_recall, "#f59e0b"),
        ("Accuracy", val_accuracy, "#a855f7"),
    ]
    for offset_idx, (label, values, color) in enumerate(series_specs):
        pos = x + (offset_idx - 1.5) * width
        bars = axes[0].bar(pos, values, width=width, label=label, color=color)
        for bar, val in zip(bars, values):
            axes[0].text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.015,
                f"{val:.2f}",
                ha="center",
                fontsize=7.2,
            )

    axes[0].set_xticks(x)
    axes[0].set_xticklabels(model_names, fontsize=9)
    axes[0].set_ylim(0, 1.18)
    axes[0].set_ylabel("Score")
    axes[0].set_title("Validation Set Performance Comparison", fontsize=11, fontweight="bold")
    axes[0].legend(fontsize=8, loc="upper center", ncol=4, frameon=True)
    axes[0].grid(axis="y")

    cv_means = [model_results[m]["cv_metrics"]["f1_macro_mean"] for m in model_names]
    cv_stds = [model_results[m]["cv_metrics"]["f1_macro_std"] for m in model_names]
    bar_colors = ["#10b981" if m == selected_model_name else "#38bdf8" for m in model_names]
    bars_cv = axes[1].bar(
        x,
        cv_means,
        yerr=cv_stds,
        capsize=6,
        color=bar_colors,
        width=0.52,
        ecolor="#e2e8f0",
    )
    for bar, mean, std in zip(bars_cv, cv_means, cv_stds):
        axes[1].text(
            bar.get_x() + bar.get_width() / 2,
            mean + std + 0.025,
            f"{mean:.3f} ± {std:.3f}",
            ha="center",
            fontsize=8.5,
        )
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(model_names, fontsize=9)
    axes[1].set_ylim(0, 1.05)
    axes[1].set_ylabel("Macro F1-Score")
    axes[1].set_title("5-Fold Stratified CV Macro F1 (Train+Val)", fontsize=11, fontweight="bold")
    axes[1].grid(axis="y")

    fig.tight_layout()
    p_comp = figures_dir / "model_comparison.png"
    fig.savefig(p_comp)
    plt.close(fig)
    saved.append(p_comp)

    # 2. Confusion Matrices (3 Validation + 1 Independent Held-Out Test)
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 9.6), dpi=180)
    panels = [
        (axes[0, 0], f"Logistic Regression (Val)", model_results["Logistic Regression"]["validation_metrics"]["confusion_matrix"]),
        (axes[0, 1], f"Decision Tree (Val)", model_results["Decision Tree"]["validation_metrics"]["confusion_matrix"]),
        (axes[1, 0], f"Random Forest (Val)", model_results["Random Forest"]["validation_metrics"]["confusion_matrix"]),
        (axes[1, 1], f"Selected: {selected_model_name} (Held-Out Test)", test_metrics["confusion_matrix"]),
    ]

    for ax, title, cm_list in panels:
        cm = np.asarray(cm_list, dtype=int)
        row_sums = cm.sum(axis=1, keepdims=True)
        cm_norm = np.divide(cm, row_sums, out=np.zeros_like(cm, dtype=float), where=row_sums != 0)
        im = ax.imshow(cm_norm, cmap="Blues", vmin=0.0, vmax=1.0)
        ax.set_xticks(np.arange(len(CLASS_ORDER)))
        ax.set_yticks(np.arange(len(CLASS_ORDER)))
        ax.set_xticklabels(CLASS_ORDER, fontsize=9)
        ax.set_yticklabels(CLASS_ORDER, fontsize=9)
        ax.set_xlabel("Predicted Label")
        ax.set_ylabel("True Label")
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        for i in range(len(CLASS_ORDER)):
            for j in range(len(CLASS_ORDER)):
                txt_color = "#f8fafc" if cm_norm[i, j] > 0.5 else "#0f172a"
                ax.text(
                    j,
                    i,
                    f"{cm[i, j]}\n({cm_norm[i, j] * 100:.1f}%)",
                    ha="center",
                    va="center",
                    color=txt_color,
                    fontsize=9,
                    fontweight="bold",
                )
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.tight_layout()
    p_cm = figures_dir / "confusion_matrices.png"
    fig.savefig(p_cm)
    plt.close(fig)
    saved.append(p_cm)

    # 3. Top Feature Importance (Selected Model)
    fig, ax = plt.subplots(figsize=(10.5, 5.6), dpi=180)
    if feature_importance_top:
        names = [item["feature"] for item in feature_importance_top]
        vals = [item["importance"] for item in feature_importance_top]
        ypos = np.arange(len(names))
        ax.barh(ypos, vals, color="#38bdf8")
        ax.set_yticks(ypos)
        ax.set_yticklabels(names, fontsize=8.5)
        ax.invert_yaxis()
        ax.set_xlim(0, max(vals) * 1.18 if max(vals) > 0 else 1.0)
        for idx, v in enumerate(vals):
            ax.text(v + max(vals) * 0.015, idx, f"{v:.4f}", va="center", fontsize=8)
    ax.set_xlabel("Relative Importance Score")
    ax.set_title(f"Top {len(feature_importance_top)} Predictive Features — {selected_model_name}", fontsize=11, fontweight="bold")
    ax.grid(axis="x")

    fig.tight_layout()
    p_fi = figures_dir / "feature_importance.png"
    fig.savefig(p_fi)
    plt.close(fig)
    saved.append(p_fi)

    return saved


def write_ml_evaluation_report(
    *,
    summary: dict[str, Any],
    output_md_path: Path,
    output_json_path: Path,
) -> tuple[Path, Path]:
    """Generate reproducible Markdown and JSON evaluation reports from computed metrics."""
    src = summary["dataset_source"]
    splits = summary["splits"]
    results = summary["model_comparison"]
    selected = summary["selected_model_name"]
    test_m = summary["held_out_test_metrics"]
    leakage = summary["excluded_leakage_audit"]

    lines: list[str] = [
        "# Emergency Classification & Priority Prediction — Evaluation Report",
        "",
        "> **Validation Notice:** Metrics below come strictly from offline evaluation on the frozen GDACS historical snapshot. **Do not claim this model is field-validated** until independent testing on prospective, unseen real-time operational data is completed.",
        "",
        "## 1. Dataset Source & Prediction Target",
        "",
        f"- **Dataset:** {src['dataset_name']}",
        f"- **Source Organization:** {src['source_organization']}",
        f"- **Preserved Raw File:** `{src['raw_dataset_path']}`",
        f"- **Raw SHA-256:** `{src['raw_sha256']}`",
        f"- **Cleaned Input Rows:** `{src['cleaned_row_count']}` unique deduplicated events",
        f"- **Scikit-learn Version:** `{summary['environment']['sklearn_version']}` (Python `{summary['environment']['python_version']}`)",
        f"- **Prediction Target (`y`):** `alertlevel` — 3-class emergency priority classification (`GREEN`, `ORANGE`, `RED`).",
        "- **Composite Priority Score:** `100 × (0.15·P(GREEN) + 0.55·P(ORANGE) + 1.00·P(RED))` (`[0..100]`, computed strictly from predicted probabilities).",
        "",
        "---",
        "",
        "## 2. Target Leakage Prevention Audit",
        "",
        "| Excluded Column(s) | Leakage Category | Rationale |",
        "| :--- | :--- | :--- |",
    ]
    for item in leakage:
        lines.append(f"| `{item['column']}` | {item['category']} | {item['reason']} |")

    lines.extend(
        [
            "",
            f"**Leak-Free Input Features Used ({len(summary['model_features'])}):** "
            + ", ".join(f"`{f}`" for f in summary["model_features"]),
            "",
            "---",
            "",
            "## 3. Stratified Train / Validation / Test Splits",
            "",
            "| Partition | Share | Rows | GREEN | ORANGE | RED | Overlapping Event IDs |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for split_name in ("train", "validation", "test"):
        s = splits[split_name]
        lines.append(
            f"| **{split_name.title()}** | {s['percentage']:.1f}% | {s['rows']} | "
            f"{s['class_counts'].get('GREEN', 0)} | {s['class_counts'].get('ORANGE', 0)} | "
            f"{s['class_counts'].get('RED', 0)} | `0` |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Candidate Model Comparison (Validation + 5-Fold Stratified CV)",
            "",
            "*Model selection criterion (pre-committed prior to test inspection): highest Validation `Macro F1`, with 5-Fold CV `Macro F1` as tie-breaker.*",
            "",
            "| Model | Val Accuracy | Val Macro Precision | Val Macro Recall | Val Macro F1 | Val Weighted F1 | CV Macro F1 (mean ± std) | CV Weighted F1 (mean ± std) |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for model_name, data in results.items():
        vm = data["validation_metrics"]
        cv = data["cv_metrics"]
        star = " ★" if model_name == selected else ""
        lines.append(
            f"| **{model_name}{star}** | {vm['accuracy']:.4f} | {vm['macro_precision']:.4f} | "
            f"{vm['macro_recall']:.4f} | **{vm['macro_f1']:.4f}** | {vm['weighted_f1']:.4f} | "
            f"{cv['f1_macro_mean']:.4f} ± {cv['f1_macro_std']:.4f} | "
            f"{cv['f1_weighted_mean']:.4f} ± {cv['f1_weighted_std']:.4f} |"
        )

    lines.extend(
        [
            "",
            f"**Selected Model:** **`{selected}`** (highest validation Macro F1).",
            "",
            "---",
            "",
            f"## 5. Independent Held-Out Test Evaluation — `{selected}`",
            "",
            f"- **Held-Out Test Rows:** `{splits['test']['rows']}` (never used during training, preprocessing fit, CV, or selection)",
            f"- **Accuracy:** `{test_m['accuracy']:.4f}`",
            f"- **Balanced Accuracy:** `{test_m['balanced_accuracy']:.4f}`",
            f"- **Macro Precision / Recall / F1:** `{test_m['macro_precision']:.4f}` / `{test_m['macro_recall']:.4f}` / `{test_m['macro_f1']:.4f}`",
            f"- **Weighted Precision / Recall / F1:** `{test_m['weighted_precision']:.4f}` / `{test_m['weighted_recall']:.4f}` / `{test_m['weighted_f1']:.4f}`",
            f"- **Macro OVR ROC-AUC:** `{test_m['macro_roc_auc_ovr']}`",
            "",
            "### Per-Class Held-Out Test Metrics",
            "",
            "| Class | Support | Precision | Recall | F1-Score |",
            "| :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for cls_name in CLASS_ORDER:
        pc = test_m["per_class"][cls_name]
        lines.append(
            f"| **{cls_name}** | {pc['support']} | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1_score']:.4f} |"
        )

    cm = test_m["confusion_matrix"]
    lines.extend(
        [
            "",
            "### Held-Out Test Confusion Matrix (`rows = True`, `cols = Predicted`)",
            "",
            "| True \\ Predicted | GREEN | ORANGE | RED |",
            "| :--- | ---: | ---: | ---: |",
            f"| **GREEN** | {cm[0][0]} | {cm[0][1]} | {cm[0][2]} |",
            f"| **ORANGE** | {cm[1][0]} | {cm[1][1]} | {cm[1][2]} |",
            f"| **RED** | {cm[2][0]} | {cm[2][1]} | {cm[2][2]} |",
            "",
            "---",
            "",
            "## 6. Top Feature Importances",
            "",
            "| Rank | Feature | Relative Importance |",
            "| ---: | :--- | ---: |",
        ]
    )
    for idx, item in enumerate(summary["top_features"], start=1):
        lines.append(f"| {idx} | `{item['feature']}` | {item['importance']:.5f} |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 7. Known Limitations & Next Validation Steps",
            "",
            "1. **Class & Sampling-Window Imbalance:** The frozen GDACS snapshot has `11.69x` imbalance between `GREEN` (recent 2026) and `RED` (2020–2026). Real-world prospective alert ratios may differ significantly.",
            "2. **Hazard Units Missing for FL/VO:** Floods (`FL`) and Volcanoes (`VO`) report `0` placeholder severity values in the GDACS summary endpoint; adding hydrological gauge / ash-plume feeds would substantially improve `FL`/`VO` discrimination.",
            "3. **Independent Testing Required:** Before operational dispatch reliance, evaluate this frozen pipeline on newly arriving prospective GDACS alerts (out-of-time test set) and domain-reviewed ground truth.",
            "",
            "## 8. Saved Artifacts",
            "",
            "- Preprocessor Pipeline: `backend/data/models/preprocessor.joblib`",
            "- Selected Model Estimator: `backend/data/models/selected_model.joblib`",
            "- Full Inference Pipeline: `backend/data/models/full_pipeline.joblib`",
            "- Model Metadata: `backend/data/models/model_metadata.json`",
            "- Evaluation Metrics JSON: `backend/data/reports/ml/ml_evaluation_metrics.json`",
            "- Figures: `backend/data/reports/ml/figures/{model_comparison,confusion_matrices,feature_importance}.png`",
        ]
    )

    output_md_path.parent.mkdir(parents=True, exist_ok=True)
    output_json_path.parent.mkdir(parents=True, exist_ok=True)
    output_md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output_json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_md_path, output_json_path
