# Disaster Intelligence & Dataset Analysis Report

## 1. Source Dataset & Integrity Verification

- **Dataset:** GDACS Global Disaster Alert and Coordination System Multi-Hazard Catalog
- **Source Organization:** UN OCHA & European Commission (GDACS)
- **Endpoint:** `https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH`
- **Retrieved At (UTC):** `2026-12-21T15:53:10.175859+00:00`
- **Preserved Raw File:** `D:\AI-Disaster-Rescue\backend\data\raw\gdacs_disasters_raw.json`
- **Raw SHA-256 Digest:** `c7c9f362a0597156d379f7f98acbbdca6af5ca75ca720bbf115e7b69914b02c2` (Integrity verified: `True`)
- **Raw Records Loaded:** `1831` features across `32` extracted columns
- **Cleaned Records Retained:** `1815` unique disaster events
- **UTC Event Window:** `2018-10-21T00:00:00+00:00` to `2026-12-21T01:00:00+00:00`

> **Source Preservation Guarantee:** All raw API GeoJSON records remain unmodified in `backend/data/raw/gdacs_disasters_raw.json`. Zero synthetic records or labels were generated.

---

## 2. Raw Data Quality Checks

| Check Category | Observed Result |
| :--- | :--- |
| Invalid / Missing Latitude | `0` |
| Invalid / Missing Longitude | `0` |
| Exact `(0, 0)` Null-Island Coordinates | `0` |
| Geometry Types Observed | `{'Point': 1831}` |
| Unexpected Hazard Codes | `[]` |
| Unexpected Alert Levels | `[]` |
| Negative Alert Scores / Severity Values | `0` / `0` |
| Chronological Inversions (`todate < fromdate`) | `0` |
| Constant / Empty Columns | `['istemporary', 'sourceid', 'polygonlabel', 'hazard_class', 'geometry_type']` |

---

## 3. Missing Value Analysis (Raw Dataset)

- **Overall Missing Cell Rate:** `9.57%` across `1831 x 32` cells
- **Columns With Missing / Blank Values:** `8` of `32`

| Column | Null (`NaN`) | Blank / Sentinel | Total Missing | Missing % | Completeness Tier |
| :--- | ---: | ---: | ---: | ---: | :--- |
| `sourceid` | 0 | 1831 | 1831 | 100.00% | SPARSE (>=80%) |
| `eventname` | 0 | 1674 | 1674 | 91.43% | SPARSE (>=80%) |
| `glide` | 0 | 1569 | 1569 | 85.69% | SPARSE (>=80%) |
| `affected_countries_iso3` | 205 | 0 | 205 | 11.20% | MODERATE (5-25%) |
| `iso3` | 0 | 171 | 171 | 9.34% | MODERATE (5-25%) |
| `severity_unit` | 0 | 136 | 136 | 7.43% | MODERATE (5-25%) |
| `severity_text` | 0 | 20 | 20 | 1.09% | LOW (<5%) |
| `country` | 0 | 3 | 3 | 0.16% | LOW (<5%) |

---

## 4. Duplicate & Near-Duplicate Analysis

- **Total Raw Rows:** `1831`
- **Unique `(eventtype, eventid)` Business Keys:** `1815`
- **Exact Full-Row Duplicates:** `16`
- **Business-Key Duplicates `(eventtype, eventid)`:** `16`
- **Episode-Key Duplicates `(eventtype, eventid, episodeid)`:** `16`
- **Geotemporal Near-Duplicates (same hazard, day, 0.01° grid):** `1`

| Hazard | Event ID | Occurrences | Alert Levels Observed | Title |
| :--- | :--- | ---: | :--- | :--- |
| `WF` | `1034441` | 2 | Green | Forest fires in South Sudan |
| `WF` | `1034442` | 2 | Green | Forest fires in South Sudan |
| `WF` | `1034466` | 2 | Green | Forest fires in Central African Republic, South Sudan |
| `WF` | `1034479` | 2 | Green | Forest fires in Central African Republic |
| `WF` | `1034480` | 2 | Green | Forest fires in Central African Republic |
| `WF` | `1034483` | 2 | Green | Forest fires in South Sudan |
| `WF` | `1034489` | 2 | Green | Forest fires in South Sudan |
| `WF` | `1034490` | 2 | Green | Forest fires in Central African Republic, South Sudan |
| `WF` | `1034493` | 2 | Green | Forest fires in South Sudan |
| `WF` | `1034495` | 2 | Green | Forest fires in South Sudan, Central African Republic |
| `WF` | `1034506` | 2 | Green | Forest fires in Central African Republic |
| `WF` | `1034508` | 2 | Green | Forest fires in Côte d'Ivoire |
| `WF` | `1034533` | 2 | Green | Forest fires in Central African Republic |
| `WF` | `1034534` | 2 | Green | Forest fires in Central African Republic |
| `WF` | `1034535` | 2 | Green | Forest fires in South Sudan, Sudan |

---

## 5. Outlier Analysis (1.5×IQR & MAD Modified Z-Score)

*Tukey 1.5*IQR fences plus MAD Modified Z-score (|M| > 3.5); severity_value is stratified strictly by eventtype to avoid mixing incompatible physical units.*

| Metric / Hazard Severity | Count | Min | Median | Q3 | Max | 1.5×IQR Outliers | MAD Outliers |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `alertscore` (global) | 1831 | 1.0 | 1.0 | 1.0 | 3.0 | 331 (18.08%) | 0 (0.0%) |
| `episodealertscore` (global) | 1831 | 0.0 | 0.5 | 0.5 | 5.6639 | 211 (11.52%) | 0 (0.0%) |
| `duration_hours` (global) | 1831 | 0.0 | 96.0 | 213.0 | 37200.0 | 56 (3.06%) | 52 (2.84%) |
| `affected_countries_count` (global) | 1831 | 0.0 | 1.0 | 1.0 | 30.0 | 448 (24.47%) | 0 (0.0%) |
| `DR` severity (`km2`) | 18 | 20967.0 | 161227.5 | 944171.5 | 1704569.0 | 0 (0.0%) | 5 (27.78%) |
| `EQ` severity (`M`) | 631 | 4.5 | 4.9 | 5.3 | 8.8 | 46 (7.29%) | 43 (6.81%) |
| `FL` severity (`unlabeled`) | 116 | 0.0 | 0.0 | 0.0 | 0.0 | 0 (0.0%) | 0 (0.0%) |
| `TC` severity (`km/h`) | 113 | 63.3329 | 212.9616 | 242.7762 | 314.8128 | 0 (0.0%) | 0 (0.0%) |
| `VO` severity (`unlabeled`) | 20 | 0.0 | 0.0 | 0.0 | 0.0 | 0 (0.0%) | 0 (0.0%) |
| `WF` severity (`ha`) | 933 | 403.0 | 7573.0 | 11619.0 | 950351.0 | 86 (9.22%) | 104 (11.15%) |

---

## 6. Documented Preprocessing Decisions

| ID | Rule | Affected Fields | Before | After | Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **DEC-01** | Remove zero-information and internal parser columns | `raw_index`, `sourceid`, `hazard_class` | 32 columns | 29 columns | 'sourceid' is 100% empty across the upstream API feed, 'hazard_class' holds a single constant GeoJSON wrapper class, and 'raw_index' is only a pre-clean row cursor. |
| **DEC-02** | Standardize string whitespace, sentinel nulls, and canonical casing | `eventtype`, `alertlevel`, `episodealertlevel`, `iso3` (+1) | 122 whitespace-padded cells | 0 whitespace-padded cells; standardized categorical labels | Ensures uniform grouping across API slices without losing missing-value provenance. |
| **DEC-03** | Parse UTC ISO-8601 timestamps and compute non-negative duration_hours | `fromdate`, `todate`, `datemodified`, `duration_hours` | Raw string timestamps (0 inverted durations) | Timezone-aware UTC timestamps + derived duration_hours | Enables reproducible time-series EDA without synthetic date imputation. |
| **DEC-04** | Validate WGS84 coordinates and numeric types | `latitude`, `longitude`, `alertscore`, `episodealertscore` (+1) | 1831 rows before coordinate validation | 1831 coordinate-valid rows | Coordinates cannot be safely guessed; invalid points must never appear on emergency maps. |
| **DEC-05** | Deduplicate multi-page/escalated (eventtype, eventid) duplicates | `eventtype`, `eventid`, `episodeid`, `alertlevel` (+1) | 1831 rows | 1815 unique disasters (16 duplicates removed) | Avoids counting escalated/repeated upstream event alerts twice in label distributions and downstream ML evaluation splits. |
| **DEC-06** | Retain extreme hazard outliers with diagnostic flags; tag missing geography without fabrication | `country_clean`, `iso3_clean`, `has_glide_code`, `has_named_event` (+2) | 171 unmapped ISO3 rows; extreme severity values unflagged | Flagged 131 IQR / 153 MAD hazard outliers; 0 real events dropped | Catastrophic Red events (major quakes, Category 5 cyclones, mega-fires) appear as statistical extremes; preserving them is essential for accurate rescue intelligence rather than winsorizing reality. |

---

## 7. Label Distribution & Exploratory Data Analysis (Cleaned Dataset)

- **Severity Alert Imbalance Ratio (Majority / Minority):** `11.69x` *(reflects stratified multi-year query windows: Red 2020–2026, Orange 2024–2026, Green latest 1,000 events in 2026)*

### Alert Severity Distribution

| Alert Level | Unique Events | Share |
| :--- | ---: | ---: |
| **GREEN** | 1484 | 81.76% |
| **ORANGE** | 204 | 11.24% |
| **RED** | 127 | 7.00% |

### Hazard Type Distribution & Severity Cross-Tab

| Hazard | Full Name | Total | Share | GREEN | ORANGE | RED | Unit | Spearman ρ (`severity` vs `alertscore`) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- | ---: |
| `WF` | Wildfire | 917 | 50.52% | 872 | 39 | 6 | `ha` | 0.0515 |
| `EQ` | Earthquake | 631 | 34.77% | 544 | 53 | 34 | `M` | 0.5507 |
| `FL` | Flood | 116 | 6.39% | 52 | 51 | 13 | `unlabeled` | N/A |
| `TC` | Tropical Cyclone | 113 | 6.23% | 7 | 36 | 70 | `km/h` | 0.5752 |
| `VO` | Volcano | 20 | 1.10% | 1 | 16 | 3 | `unlabeled` | N/A |
| `DR` | Drought | 18 | 0.99% | 8 | 9 | 1 | `km2` | 0.4286 |

### Geospatial Coverage & Top Regions

- **Latitude Span:** `-64.822°` to `65.224°`
- **Longitude Span:** `-179.9988°` to `179.9356°`
- **Hemisphere Split:** Northern=1116, Southern=699 | Eastern=1433, Western=382

| Rank | Country / Maritime Region | Unique Events |
| ---: | :--- | ---: |
| 1 | Australia | 269 |
| 2 | South Sudan | 174 |
| 3 | Indonesia | 93 |
| 4 | Central African Republic | 59 |
| 5 | United States | 43 |
| 6 | Nigeria | 40 |
| 7 | Russia | 39 |
| 8 | South Sudan, Central African Republic | 36 |
| 9 | Brazil | 36 |
| 10 | Philippines | 34 |
| 11 | India | 34 |
| 12 | China | 32 |

---

## 8. Reproducible Visualizations & Artifacts

- Cleaned Dataset: `backend/data/processed/gdacs_disasters_cleaned.csv`
- Preprocessing Decisions Audit JSON: `backend/data/processed/preprocessing_decisions.json`
- Interactive Leaflet Geospatial Map: `backend/data/reports/disaster_geospatial_map.html`
- Static Visualizations (`backend/data/reports/figures/`):
  - `label_distribution.png`
  - `missing_values.png`
  - `outlier_distributions.png`
  - `temporal_and_geography.png`
  - `geographical_distribution.png`
