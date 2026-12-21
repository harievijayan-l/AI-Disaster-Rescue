"""Static Matplotlib charts and standalone interactive Leaflet geospatial disaster map."""

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ALERT_HEX = {"RED": "#ef4444", "ORANGE": "#f59e0b", "GREEN": "#10b981"}
HAZARD_COLORS = {
    "EQ": "#38bdf8",
    "TC": "#a855f7",
    "FL": "#06b6d4",
    "WF": "#f97316",
    "VO": "#f43f5e",
    "DR": "#eab308",
}


def _configure_dark_style() -> None:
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


def generate_eda_charts(
    *,
    raw_df: pd.DataFrame,
    cleaned_df: pd.DataFrame,
    missing_summary: dict[str, Any],
    figures_dir: Path,
) -> list[Path]:
    """Render reproducible high-resolution EDA, missingness, outlier, and map PNG figures."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    _configure_dark_style()
    saved_paths: list[Path] = []

    # 1. Label Distribution (Alert Severity, Hazard Type, Contingency Heatmap)
    fig, axes = plt.subplots(1, 3, figsize=(17, 5), dpi=180)
    alert_order = [lvl for lvl in ("GREEN", "ORANGE", "RED") if lvl in cleaned_df["alertlevel"].values]
    alert_counts = [int((cleaned_df["alertlevel"] == lvl).sum()) for lvl in alert_order]
    bars = axes[0].bar(
        alert_order,
        alert_counts,
        color=[ALERT_HEX[lvl] for lvl in alert_order],
        edgecolor="#0f172a",
    )
    axes[0].set_title("Alert Severity Label Distribution", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("Event Count")
    axes[0].grid(axis="y")
    for bar, val in zip(bars, alert_counts):
        axes[0].text(bar.get_x() + bar.get_width() / 2, val + max(alert_counts) * 0.02, f"{val}", ha="center", fontsize=9)

    hazard_series = cleaned_df["hazard_label"].value_counts()
    y_pos = np.arange(len(hazard_series))
    axes[1].barh(y_pos, hazard_series.values, color="#38bdf8")
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels(hazard_series.index)
    axes[1].invert_yaxis()
    axes[1].set_xlim(0, max(hazard_series.values) * 1.16)
    axes[1].set_title("Disaster Hazard Type Distribution", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Event Count")
    axes[1].grid(axis="x")
    for idx, val in enumerate(hazard_series.values):
        axes[1].text(val + max(hazard_series.values) * 0.02, idx, f"{val}", va="center", fontsize=9)

    ctab = pd.crosstab(cleaned_df["hazard_label"], cleaned_df["alertlevel"]).reindex(
        index=hazard_series.index,
        columns=alert_order,
        fill_value=0,
    )
    left = np.zeros(len(ctab))
    y_idx = np.arange(len(ctab))
    for lvl in alert_order:
        vals = ctab[lvl].values
        axes[2].barh(y_idx, vals, left=left, label=lvl, color=ALERT_HEX[lvl])
        left += vals
    axes[2].set_yticks(y_idx)
    axes[2].set_yticklabels(ctab.index)
    axes[2].invert_yaxis()
    axes[2].set_xlim(0, max(left) * 1.1)
    axes[2].set_title("Hazard Type by Alert Level", fontsize=11, fontweight="bold")
    axes[2].set_xlabel("Unique Events")
    axes[2].legend(loc="lower right", fontsize=8.5)
    axes[2].grid(axis="x")

    fig.tight_layout()
    p_labels = figures_dir / "label_distribution.png"
    fig.savefig(p_labels)
    plt.close(fig)
    saved_paths.append(p_labels)

    # 2. Missing Value Analysis (Raw Dataset)
    miss_cols = [c for c in missing_summary.get("columns", []) if c["total_missing_count"] > 0]
    fig, ax = plt.subplots(figsize=(10, max(3.6, len(miss_cols) * 0.55)), dpi=180)
    if miss_cols:
        labels = [c["column"] for c in miss_cols]
        pcts = [c["missing_pct"] for c in miss_cols]
        colors = ["#f43f5e" if p >= 80 else ("#f59e0b" if p >= 10 else "#38bdf8") for p in pcts]
        ypos = np.arange(len(labels))
        ax.barh(ypos, pcts, color=colors)
        ax.set_yticks(ypos)
        ax.set_yticklabels(labels)
        ax.invert_yaxis()
        ax.set_xlim(0, 112)
        ax.set_xlabel("Missing / Blank Percentage (%)")
        ax.set_title(
            f"Raw Dataset Missingness Profile (n={len(raw_df)} raw features)",
            fontsize=11,
            fontweight="bold",
        )
        ax.grid(axis="x")
        for idx, item in enumerate(miss_cols):
            ax.text(
                item["missing_pct"] + 1.5,
                idx,
                f"{item['missing_pct']:.1f}% ({item['total_missing_count']})",
                va="center",
                fontsize=8.5,
            )
    else:
        ax.text(0.5, 0.5, "No Missing Values Detected", ha="center", va="center")

    fig.tight_layout()
    p_missing = figures_dir / "missing_values.png"
    fig.savefig(p_missing)
    plt.close(fig)
    saved_paths.append(p_missing)

    # 3. Outlier & Distribution Diagnostics (Episode Alert Score, Earthquake Mag, Cyclone Wind, Wildfire Area)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.5), dpi=180)
    specs = [
        (axes[0, 0], "Episode Alert Score by Alert Tier", None),
        (axes[0, 1], "Earthquake Magnitude (M) Boxplot", ("EQ", False)),
        (axes[1, 0], "Tropical Cyclone Wind Speed (km/h)", ("TC", False)),
        (axes[1, 1], "Wildfire Burned Area (ha, log10 scale)", ("WF", True)),
    ]

    # Panel 0: Continuous episodealertscore grouped by GREEN/ORANGE/RED (shows genuine within-tier spread & outliers)
    box_data = [
        pd.to_numeric(cleaned_df.loc[cleaned_df["alertlevel"] == lvl, "episodealertscore"], errors="coerce")
        .dropna()
        .values
        for lvl in alert_order
    ]
    if any(len(arr) > 0 for arr in box_data):
        bp = axes[0, 0].boxplot(box_data, tick_labels=alert_order, patch_artist=True)
        for patch, lvl in zip(bp["boxes"], alert_order):
            patch.set_facecolor(ALERT_HEX[lvl])
            patch.set_alpha(0.6)
    axes[0, 0].set_title(specs[0][1], fontsize=10, fontweight="bold")
    axes[0, 0].set_ylabel("GDACS Episode Alert Score")
    axes[0, 0].grid(axis="y")

    for ax, title, cfg in specs[1:]:
        hazard_code, use_log = cfg
        sub = cleaned_df.loc[cleaned_df["eventtype"] == hazard_code, "severity_value"].dropna()
        if len(sub) > 0:
            vals = np.log10(np.maximum(sub.values, 1.0)) if use_log else sub.values
            bp = ax.boxplot([vals], tick_labels=[hazard_code], patch_artist=True, orientation="horizontal")
            bp["boxes"][0].set_facecolor(HAZARD_COLORS.get(hazard_code, "#38bdf8"))
            bp["boxes"][0].set_alpha(0.65)
            q1, q3 = np.quantile(vals, [0.25, 0.75])
            iqr = q3 - q1
            ax.axvline(q3 + 1.5 * iqr, color="#f43f5e", linestyle="--", linewidth=1.2, label="Upper 1.5xIQR")
            ax.legend(loc="lower right", fontsize=8)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.grid(axis="x")

    fig.tight_layout()
    p_outliers = figures_dir / "outlier_distributions.png"
    fig.savefig(p_outliers)
    plt.close(fig)
    saved_paths.append(p_outliers)

    # 4. Temporal Trend & Top Affected Countries
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.2), dpi=180)
    monthly = (
        cleaned_df.dropna(subset=["event_month"])
        .groupby(["event_month", "alertlevel"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=alert_order, fill_value=0)
        .sort_index()
    )
    if len(monthly) > 0:
        x_idx = np.arange(len(monthly))
        bottom = np.zeros(len(monthly))
        for lvl in alert_order:
            axes[0].bar(x_idx, monthly[lvl].values, bottom=bottom, label=lvl, color=ALERT_HEX[lvl], width=0.75)
            bottom += monthly[lvl].values
        step = max(1, len(monthly) // 10)
        axes[0].set_xticks(x_idx[::step])
        axes[0].set_xticklabels(monthly.index[::step], rotation=40, ha="right", fontsize=8)
        axes[0].set_yscale("log")
        axes[0].legend(fontsize=8.5, loc="upper left")
    axes[0].set_title("Monthly Frequency by Alert Tier (Log Scale, Stratified Windows)", fontsize=10.5, fontweight="bold")
    axes[0].set_ylabel("Event Count (log10)")
    axes[0].grid(axis="y")

    top_c = cleaned_df["country_clean"].value_counts().head(12)
    cy = np.arange(len(top_c))
    axes[1].barh(cy, top_c.values, color="#06b6d4")
    axes[1].set_yticks(cy)
    axes[1].set_yticklabels(top_c.index, fontsize=8.5)
    axes[1].invert_yaxis()
    axes[1].set_xlim(0, max(top_c.values) * 1.15)
    axes[1].set_title("Top 12 Country / Maritime Regions by Incident Count", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Unique Events")
    axes[1].grid(axis="x")
    for idx, val in enumerate(top_c.values):
        axes[1].text(val + max(top_c.values) * 0.02, idx, f"{val}", va="center", fontsize=8.5)

    fig.tight_layout()
    p_eda = figures_dir / "temporal_and_geography.png"
    fig.savefig(p_eda)
    plt.close(fig)
    saved_paths.append(p_eda)

    # 5. Global Geospatial Distribution Plot (Static High-DPI Equirectangular Map)
    fig, ax = plt.subplots(figsize=(14, 7), dpi=200)
    ax.set_xlim(-185, 185)
    ax.set_ylim(-92, 92)
    ax.axhline(0, color="#334155", linewidth=0.9, linestyle=":")
    ax.axvline(0, color="#334155", linewidth=0.9, linestyle=":")
    ax.grid(True, linestyle=":", alpha=0.5)

    for lvl in alert_order:
        sub = cleaned_df[cleaned_df["alertlevel"] == lvl]
        sizes = 18 + np.clip(sub["alertscore"].fillna(1.0).values, 0.5, 4.0) * 26
        ax.scatter(
            sub["longitude"],
            sub["latitude"],
            s=sizes,
            c=ALERT_HEX[lvl],
            alpha=0.72 if lvl == "GREEN" else 0.88,
            edgecolors="#020617",
            linewidths=0.45,
            label=f"{lvl} (n={len(sub)})",
            zorder=2 if lvl == "GREEN" else (3 if lvl == "ORANGE" else 4),
        )

    ax.set_title(
        f"Global Geospatial Distribution of {len(cleaned_df)} GDACS Disaster Events (Colored by Alert Level)",
        fontsize=12,
        fontweight="bold",
    )
    ax.set_xlabel("Longitude (Degrees East / West)")
    ax.set_ylabel("Latitude (Degrees North / South)")
    ax.legend(loc="lower left", title="Severity Label", fontsize=9)

    fig.tight_layout()
    p_geo = figures_dir / "geographical_distribution.png"
    fig.savefig(p_geo)
    plt.close(fig)
    saved_paths.append(p_geo)

    return saved_paths


def generate_interactive_geospatial_map(
    *,
    cleaned_df: pd.DataFrame,
    output_html_path: Path,
) -> Path:
    """Build a self-contained interactive Leaflet/OpenStreetMap geospatial explorer HTML."""
    output_html_path.parent.mkdir(parents=True, exist_ok=True)

    records = []
    for _, row in cleaned_df.iterrows():
        records.append(
            {
                "event_id": str(row.get("eventid", "")),
                "event_type": str(row.get("eventtype", "")),
                "hazard_label": str(row.get("hazard_label", "")),
                "alert_level": str(row.get("alertlevel", "")),
                "alert_score": None if pd.isna(row.get("alertscore")) else float(row["alertscore"]),
                "name": str(row.get("name") or row.get("hazard_label") or ""),
                "country": str(row.get("country_clean") or ""),
                "severity_text": "" if pd.isna(row.get("severity_text")) else str(row["severity_text"]),
                "fromdate": row["fromdate"].isoformat() if pd.notna(row.get("fromdate")) else "",
                "lat": float(row["latitude"]),
                "lon": float(row["longitude"]),
                "report_url": "" if pd.isna(row.get("report_url")) else str(row["report_url"]),
            }
        )

    payload_json = json.dumps(records, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Disaster Intelligence — Interactive Geospatial Analysis Map</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #070d19; color: #e2e8f0; }}
    .topbar {{
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 12px; padding: 12px 18px; background: #0f172a; border-bottom: 1px solid #1e293b;
    }}
    .title {{ font-weight: 700; font-size: 15px; color: #f8fafc; }}
    .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: 12px; }}
    select {{
      background: #1e293b; color: #f8fafc; border: 1px solid #334155;
      border-radius: 6px; padding: 5px 10px; font-size: 12px;
    }}
    .stat-pill {{
      background: #1e293b; border: 1px solid #334155; border-radius: 999px;
      padding: 4px 10px; font-size: 12px; color: #38bdf8;
    }}
    #map {{ width: 100%; height: calc(100vh - 58px); background: #07101f; }}
    .leaflet-tile-pane.dark-filter {{ filter: invert(100%) hue-rotate(180deg) brightness(95%) contrast(90%); }}
  </style>
</head>
<body>
  <div class="topbar">
    <div class="title">GDACS Disaster Intelligence — Geospatial Hotspots ({len(records)} Deduplicated Real Events)</div>
    <div class="controls">
      <label>Alert:
        <select id="alertFilter">
          <option value="ALL">All Alert Levels</option>
          <option value="RED">RED</option>
          <option value="ORANGE">ORANGE</option>
          <option value="GREEN">GREEN</option>
        </select>
      </label>
      <label>Hazard:
        <select id="hazardFilter">
          <option value="ALL">All Hazard Types</option>
          <option value="EQ">EQ — Earthquake</option>
          <option value="TC">TC — Tropical Cyclone</option>
          <option value="FL">FL — Flood</option>
          <option value="WF">WF — Wildfire</option>
          <option value="VO">VO — Volcano</option>
          <option value="DR">DR — Drought</option>
        </select>
      </label>
      <span id="visibleCount" class="stat-pill">Showing {len(records)}</span>
    </div>
  </div>
  <div id="map"></div>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const DISASTERS = {payload_json};
    const COLORS = {{ RED: "#ef4444", ORANGE: "#f59e0b", GREEN: "#10b981" }};
    const map = L.map("map", {{ worldCopyJump: true }}).setView([15, 10], 2);
    const tilePane = map.getPane("tilePane");
    if (tilePane) tilePane.classList.add("dark-filter");
    L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
      attribution: "&copy; OpenStreetMap contributors | Source: GDACS (UN/EC)",
      maxZoom: 18
    }}).addTo(map);

    const layerGroup = L.layerGroup().addTo(map);
    const alertSel = document.getElementById("alertFilter");
    const hazardSel = document.getElementById("hazardFilter");
    const countBadge = document.getElementById("visibleCount");

    function renderMarkers() {{
      layerGroup.clearLayers();
      const alertVal = alertSel.value;
      const hazardVal = hazardSel.value;
      let shown = 0;
      for (const item of DISASTERS) {{
        if (alertVal !== "ALL" && item.alert_level !== alertVal) continue;
        if (hazardVal !== "ALL" && item.event_type !== hazardVal) continue;
        shown++;
        const color = COLORS[item.alert_level] || "#38bdf8";
        const radius = Math.max(4, Math.min(13, 3.5 + (item.alert_score || 1) * 2.4));
        const marker = L.circleMarker([item.lat, item.lon], {{
          radius,
          color: "#020617",
          weight: 1,
          fillColor: color,
          fillOpacity: item.alert_level === "GREEN" ? 0.72 : 0.9
        }});
        marker.bindPopup(
          `<strong>${{item.name}}</strong><br/>` +
          `Hazard: <b>${{item.hazard_label}}</b> (${{item.event_type}})<br/>` +
          `Alert: <b>${{item.alert_level}}</b> (score: ${{item.alert_score ?? "N/A"}})<br/>` +
          `Country: ${{item.country}}<br/>` +
          `Coords: ${{item.lat.toFixed(3)}}, ${{item.lon.toFixed(3)}}<br/>` +
          `Severity: ${{item.severity_text || "N/A"}}<br/>` +
          `Start UTC: ${{item.fromdate}}${{item.report_url ? `<br/><a href="${{item.report_url}}" target="_blank">Official GDACS Report</a>` : ""}}`
        );
        marker.addTo(layerGroup);
      }}
      countBadge.textContent = `Showing ${{shown}} / ${{DISASTERS.length}}`;
    }}

    alertSel.addEventListener("change", renderMarkers);
    hazardSel.addEventListener("change", renderMarkers);
    renderMarkers();
  </script>
</body>
</html>
"""
    output_html_path.write_text(html, encoding="utf-8")
    return output_html_path
