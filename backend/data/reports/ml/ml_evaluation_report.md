# Emergency Classification & Priority Prediction — Evaluation Report

> **Validation Notice:** Metrics below come strictly from offline evaluation on the frozen GDACS historical snapshot. **Do not claim this model is field-validated** until independent testing on prospective, unseen real-time operational data is completed.

## 1. Dataset Source & Prediction Target

- **Dataset:** GDACS Global Disaster Alert and Coordination System Multi-Hazard Catalog
- **Source Organization:** UN OCHA & European Commission (GDACS)
- **Preserved Raw File:** `D:\AI-Disaster-Rescue\backend\data\raw\gdacs_disasters_raw.json`
- **Raw SHA-256:** `c7c9f362a0597156d379f7f98acbbdca6af5ca75ca720bbf115e7b69914b02c2`
- **Cleaned Input Rows:** `1815` unique deduplicated events
- **Scikit-learn Version:** `1.6.1` (Python `3.13.14`)
- **Prediction Target (`y`):** `alertlevel` — 3-class emergency priority classification (`GREEN`, `ORANGE`, `RED`).
- **Composite Priority Score:** `100 × (0.15·P(GREEN) + 0.55·P(ORANGE) + 1.00·P(RED))` (`[0..100]`, computed strictly from predicted probabilities).

---

## 2. Target Leakage Prevention Audit

| Excluded Column(s) | Leakage Category | Rationale |
| :--- | :--- | :--- |
| `alertscore` | Direct target leakage | 1:1 deterministic encoding of alertlevel (GREEN=1, ORANGE=2, RED=3). |
| `episodealertlevel, episodealertscore` | Direct target leakage | Derived directly from the same upstream GDACS alert scoring system. |
| `severity_text` | Text label leakage | Contains literal target words (e.g. 'Green impact for forestfire'); only numeric EQ depth_km is extracted. |
| `glide, has_glide_code` | Post-hoc leakage | GLIDE identifiers are assigned after severe escalation (0.3% GREEN vs 75.5% ORANGE / 81.1% RED). |
| `eventname, has_named_event` | Post-hoc leakage | Official disaster names are assigned disproportionately to major storms/events after impact escalation. |
| `event_year, event_month, fromdate, todate, datemodified` | Sampling-window leakage | Stratified API fetch windows put 99.7% of GREEN records in 2026 vs RED/ORANGE spanning 2018-2026. |
| `duration_hours` | Post-hoc leakage | Total event duration is unknown at initial emergency triage time. |
| `is_severity_outlier_iqr, is_severity_outlier_mad` | Split leakage | Computed globally across all rows prior to train/validation/test splitting. |
| `eventid, episodeid, iscurrent, report_url, name, description` | Identifier / free-text leakage | Administrative identifiers, lifecycle flags, and free text excluded from tabular baseline. |
| `severity_value (raw mixed unit)` | Unit heterogeneity | Split into unit-consistent hazard-specific columns (eq_magnitude, tc_wind_kmh, wf_area_ha_log1p, dr_area_km2_log1p). |

**Leak-Free Input Features Used (12):** `eventtype`, `source`, `iso3_clean`, `latitude`, `longitude`, `abs_latitude`, `affected_countries_count`, `eq_magnitude`, `eq_depth_km`, `tc_wind_kmh`, `wf_area_ha_log1p`, `dr_area_km2_log1p`

---

## 3. Stratified Train / Validation / Test Splits

| Partition | Share | Rows | GREEN | ORANGE | RED | Overlapping Event IDs |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Train** | 60.0% | 1089 | 890 | 122 | 77 | `0` |
| **Validation** | 20.0% | 363 | 297 | 41 | 25 | `0` |
| **Test** | 20.0% | 363 | 297 | 41 | 25 | `0` |

---

## 4. Candidate Model Comparison (Validation + 5-Fold Stratified CV)

*Model selection criterion (pre-committed prior to test inspection): highest Validation `Macro F1`, with 5-Fold CV `Macro F1` as tie-breaker.*

| Model | Val Accuracy | Val Macro Precision | Val Macro Recall | Val Macro F1 | Val Weighted F1 | CV Macro F1 (mean ± std) | CV Weighted F1 (mean ± std) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Logistic Regression ★** | 0.9118 | 0.7780 | 0.8522 | **0.8107** | 0.9165 | 0.7328 ± 0.0385 | 0.8919 ± 0.0177 |
| **Decision Tree** | 0.8457 | 0.6433 | 0.7868 | **0.6917** | 0.8642 | 0.6937 ± 0.0291 | 0.8695 ± 0.0118 |
| **Random Forest** | 0.9146 | 0.7694 | 0.8341 | **0.7984** | 0.9189 | 0.7441 ± 0.0411 | 0.9057 ± 0.0175 |

**Selected Model:** **`Logistic Regression`** (highest validation Macro F1).

---

## 5. Independent Held-Out Test Evaluation — `Logistic Regression`

- **Held-Out Test Rows:** `363` (never used during training, preprocessing fit, CV, or selection)
- **Accuracy:** `0.8678`
- **Balanced Accuracy:** `0.7906`
- **Macro Precision / Recall / F1:** `0.7134` / `0.7906` / `0.7394`
- **Weighted Precision / Recall / F1:** `0.9060` / `0.8678` / `0.8811`
- **Macro OVR ROC-AUC:** `0.9454`

### Per-Class Held-Out Test Metrics

| Class | Support | Precision | Recall | F1-Score |
| :--- | ---: | ---: | ---: | ---: |
| **GREEN** | 297 | 0.9852 | 0.8956 | 0.9383 |
| **ORANGE** | 41 | 0.4627 | 0.7561 | 0.5741 |
| **RED** | 25 | 0.6923 | 0.7200 | 0.7059 |

### Held-Out Test Confusion Matrix (`rows = True`, `cols = Predicted`)

| True \ Predicted | GREEN | ORANGE | RED |
| :--- | ---: | ---: | ---: |
| **GREEN** | 266 | 29 | 2 |
| **ORANGE** | 4 | 31 | 6 |
| **RED** | 0 | 7 | 18 |

---

## 6. Top Feature Importances

| Rank | Feature | Relative Importance |
| ---: | :--- | ---: |
| 1 | `cat_iso__iso3_clean_CHL` | 1.36599 |
| 2 | `num__eq_depth_km` | 1.26033 |
| 3 | `cat_iso__iso3_clean_UNK` | 1.21402 |
| 4 | `cat_iso__iso3_clean_USA` | 1.20862 |
| 5 | `cat_low__eventtype_EQ` | 1.10587 |
| 6 | `cat_low__eventtype_TC` | 1.07247 |
| 7 | `cat_iso__iso3_clean_PHL` | 0.99547 |
| 8 | `cat_iso__iso3_clean_IND` | 0.96319 |
| 9 | `num__eq_magnitude` | 0.92364 |
| 10 | `cat_iso__iso3_clean_MEX` | 0.91452 |
| 11 | `cat_iso__iso3_clean_infrequent_sklearn` | 0.90204 |
| 12 | `cat_iso__iso3_clean_ETH` | 0.88029 |
| 13 | `cat_iso__iso3_clean_JPN` | 0.86730 |
| 14 | `cat_iso__iso3_clean_RUS` | 0.85661 |
| 15 | `cat_iso__iso3_clean_CHN` | 0.79619 |

---

## 7. Known Limitations & Next Validation Steps

1. **Class & Sampling-Window Imbalance:** The frozen GDACS snapshot has `11.69x` imbalance between `GREEN` (recent 2026) and `RED` (2020–2026). Real-world prospective alert ratios may differ significantly.
2. **Hazard Units Missing for FL/VO:** Floods (`FL`) and Volcanoes (`VO`) report `0` placeholder severity values in the GDACS summary endpoint; adding hydrological gauge / ash-plume feeds would substantially improve `FL`/`VO` discrimination.
3. **Independent Testing Required:** Before operational dispatch reliance, evaluate this frozen pipeline on newly arriving prospective GDACS alerts (out-of-time test set) and domain-reviewed ground truth.

## 8. Saved Artifacts

- Preprocessor Pipeline: `backend/data/models/preprocessor.joblib`
- Selected Model Estimator: `backend/data/models/selected_model.joblib`
- Full Inference Pipeline: `backend/data/models/full_pipeline.joblib`
- Model Metadata: `backend/data/models/model_metadata.json`
- Evaluation Metrics JSON: `backend/data/reports/ml/ml_evaluation_metrics.json`
- Figures: `backend/data/reports/ml/figures/{model_comparison,confusion_matrices,feature_importance}.png`
