"""Non-destructive loader for preserved raw GDACS GeoJSON disaster datasets."""

import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.intelligence.dataset_fetcher import (
    RAW_DATASET_PATH,
    RAW_MANIFEST_PATH,
    SourceIntegrityStatus,
    verify_raw_integrity,
)


def _extract_report_url(raw_url: Any) -> str | None:
    if isinstance(raw_url, dict):
        return raw_url.get("report") or raw_url.get("details") or raw_url.get("geometry")
    if isinstance(raw_url, str):
        return raw_url
    return None


def flatten_gdacs_features(features: list[dict[str, Any]]) -> pd.DataFrame:
    """Flatten untouched GeoJSON Feature records into a raw tabular DataFrame."""
    rows: list[dict[str, Any]] = []
    for idx, feat in enumerate(features):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        sev = props.get("severitydata") or {}
        affected = props.get("affectedcountries")

        lon = coords[0] if isinstance(coords, list) and len(coords) >= 2 else None
        lat = coords[1] if isinstance(coords, list) and len(coords) >= 2 else None

        affected_list = affected if isinstance(affected, list) else []
        affected_iso3 = [
            str(item.get("iso3")).strip()
            for item in affected_list
            if isinstance(item, dict) and item.get("iso3")
        ]

        rows.append(
            {
                "raw_index": idx,
                "eventid": props.get("eventid"),
                "episodeid": props.get("episodeid"),
                "eventtype": props.get("eventtype"),
                "eventname": props.get("eventname"),
                "name": props.get("name"),
                "description": props.get("description"),
                "alertlevel": props.get("alertlevel"),
                "alertscore": props.get("alertscore"),
                "episodealertlevel": props.get("episodealertlevel"),
                "episodealertscore": props.get("episodealertscore"),
                "severity_value": sev.get("severity") if isinstance(sev, dict) else None,
                "severity_unit": sev.get("severityunit") if isinstance(sev, dict) else None,
                "severity_text": sev.get("severitytext") if isinstance(sev, dict) else None,
                "country": props.get("country"),
                "iso3": props.get("iso3"),
                "glide": props.get("glide"),
                "fromdate": props.get("fromdate"),
                "todate": props.get("todate"),
                "datemodified": props.get("datemodified"),
                "iscurrent": props.get("iscurrent"),
                "istemporary": props.get("istemporary"),
                "source": props.get("source"),
                "sourceid": props.get("sourceid"),
                "polygonlabel": props.get("polygonlabel"),
                "hazard_class": props.get("Class"),
                "geometry_type": geom.get("type"),
                "longitude": lon,
                "latitude": lat,
                "affected_countries_count": len(affected_list) if affected is not None else 0,
                "affected_countries_iso3": ",".join(affected_iso3) if affected_iso3 else None,
                "report_url": _extract_report_url(props.get("url")),
            }
        )

    return pd.DataFrame(rows)


def load_raw_gdacs_dataframe(
    *,
    dataset_path: Path = RAW_DATASET_PATH,
    manifest_path: Path = RAW_MANIFEST_PATH,
) -> tuple[pd.DataFrame, SourceIntegrityStatus, dict[str, Any]]:
    """Verify source integrity and load the preserved raw GDACS dataset without modification."""
    integrity = verify_raw_integrity(dataset_path=dataset_path, manifest_path=manifest_path)
    if not integrity.integrity_verified:
        raise RuntimeError(
            "Raw dataset integrity verification failed: SHA-256 checksum mismatch against source_manifest.json"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    features = list(payload.get("features") or [])
    raw_df = flatten_gdacs_features(features)
    return raw_df, integrity, manifest
