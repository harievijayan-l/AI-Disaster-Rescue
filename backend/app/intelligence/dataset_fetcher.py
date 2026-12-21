"""Immutable raw dataset acquisition and SHA-256 provenance verification for GDACS."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
RAW_DATASET_PATH = RAW_DATA_DIR / "gdacs_disasters_raw.json"
RAW_MANIFEST_PATH = RAW_DATA_DIR / "source_manifest.json"

GDACS_BASE_URL = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
DEFAULT_EVENT_TYPES = "EQ;TC;FL;VO;WF;DR"

# Official multi-alert query slices capturing multi-year Red/Orange/Green labelled records.
DEFAULT_QUERY_SLICES: tuple[tuple[str, str, str], ...] = (
    ("red", "2020-01-01", "2026-12-20"),
    ("orange", "2024-01-01", "2026-12-20"),
    ("green", "2026-01-01", "2026-12-20"),
)


@dataclass(frozen=True)
class SourceIntegrityStatus:
    """Provenance and SHA-256 integrity status of the preserved raw dataset."""

    dataset_path: Path
    manifest_path: Path
    sha256: str
    expected_sha256: str
    integrity_verified: bool
    feature_count: int


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file without modifying its contents."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_raw_integrity(
    dataset_path: Path = RAW_DATASET_PATH,
    manifest_path: Path = RAW_MANIFEST_PATH,
) -> SourceIntegrityStatus:
    """Verify the untouched raw source file matches the SHA-256 digest in source_manifest.json."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Raw dataset not found: {dataset_path}")
    if not manifest_path.exists():
        raise FileNotFoundError(f"Source manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha = compute_sha256(dataset_path)
    expected_sha = str(manifest.get("raw_file_sha256", ""))
    return SourceIntegrityStatus(
        dataset_path=dataset_path,
        manifest_path=manifest_path,
        sha256=actual_sha,
        expected_sha256=expected_sha,
        integrity_verified=(actual_sha == expected_sha and bool(expected_sha)),
        feature_count=int(manifest.get("total_raw_features", 0)),
    )


def _fetch_gdacs_page(
    *,
    alert_level: str,
    from_date: str,
    to_date: str,
    page_number: int,
    page_size: int = 100,
    timeout: int = 30,
) -> tuple[str, list[dict[str, Any]]]:
    url = (
        f"{GDACS_BASE_URL}?eventlist={DEFAULT_EVENT_TYPES}"
        f"&alertlevel={alert_level}&fromdate={from_date}&todate={to_date}"
        f"&pagesize={page_size}&pagenumber={page_number}"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "DisasterRescueIntelligence/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_text = resp.read().decode("utf-8").strip()
        if not raw_text:
            return url, []
        payload = json.loads(raw_text)
        return url, list(payload.get("features") or [])


def fetch_and_preserve_raw_dataset(
    *,
    dataset_path: Path = RAW_DATASET_PATH,
    manifest_path: Path = RAW_MANIFEST_PATH,
    overwrite: bool = False,
    max_pages_per_slice: int = 15,
) -> SourceIntegrityStatus:
    """Fetch untouched GDACS GeoJSON records if absent (or overwrite=True) and lock SHA-256."""
    if dataset_path.exists() and manifest_path.exists() and not overwrite:
        status = verify_raw_integrity(dataset_path=dataset_path, manifest_path=manifest_path)
        if not status.integrity_verified:
            raise RuntimeError(
                "Preserved raw dataset checksum mismatch! Original source file may have been altered."
            )
        return status

    dataset_path.parent.mkdir(parents=True, exist_ok=True)
    all_features: list[dict[str, Any]] = []
    query_log: list[dict[str, Any]] = []

    for alert_level, from_date, to_date in DEFAULT_QUERY_SLICES:
        for page in range(1, max_pages_per_slice + 1):
            try:
                request_url, features = _fetch_gdacs_page(
                    alert_level=alert_level,
                    from_date=from_date,
                    to_date=to_date,
                    page_number=page,
                )
            except urllib.error.HTTPError as err:
                query_log.append(
                    {
                        "alertlevel": alert_level,
                        "fromdate": from_date,
                        "todate": to_date,
                        "pagenumber": page,
                        "http_error": err.code,
                        "records_returned": 0,
                    }
                )
                break

            if not features:
                break

            all_features.extend(features)
            query_log.append(
                {
                    "alertlevel": alert_level,
                    "fromdate": from_date,
                    "todate": to_date,
                    "pagenumber": page,
                    "url": request_url,
                    "records_returned": len(features),
                }
            )
            if len(features) < 100:
                break

    if not all_features:
        raise RuntimeError("No features downloaded from GDACS API; raw dataset was not written.")

    # Preserve verbatim feature payloads inside a standard GeoJSON FeatureCollection.
    snapshot_payload = {
        "type": "FeatureCollection",
        "features": all_features,
    }
    dataset_path.write_text(
        json.dumps(snapshot_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    sha256_digest = compute_sha256(dataset_path)

    manifest = {
        "dataset_name": "GDACS Global Disaster Alert and Coordination System Multi-Hazard Catalog",
        "source_organization": "UN OCHA & European Commission (GDACS)",
        "api_endpoint": GDACS_BASE_URL,
        "event_types_requested": DEFAULT_EVENT_TYPES.split(";"),
        "query_slices": [
            {"alertlevel": a, "fromdate": f, "todate": t} for a, f, t in DEFAULT_QUERY_SLICES
        ],
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_raw_features": len(all_features),
        "raw_file": dataset_path.name,
        "raw_file_sha256": sha256_digest,
        "notes": (
            "Untouched raw API features preserved verbatim for reproducible disaster intelligence "
            "analysis. Contains authentic upstream missing values, duplicate event updates, and multi-hazard outliers."
        ),
        "query_log": query_log,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return verify_raw_integrity(dataset_path=dataset_path, manifest_path=manifest_path)


if __name__ == "__main__":
    result = fetch_and_preserve_raw_dataset(overwrite=False)
    print(
        f"Preserved raw GDACS snapshot: {result.feature_count} features | "
        f"SHA-256={result.sha256} | verified={result.integrity_verified}"
    )
