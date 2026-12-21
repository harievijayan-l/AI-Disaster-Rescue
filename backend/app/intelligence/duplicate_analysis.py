"""Exact, business-key, and geospatial-temporal near-duplicate detection."""

from typing import Any

import pandas as pd


def analyze_duplicates(df: pd.DataFrame) -> dict[str, Any]:
    """Identify exact duplicates, business-key duplicates, and coordinate-date near-duplicates."""
    total_rows = int(len(df))
    if total_rows == 0:
        return {
            "total_rows": 0,
            "exact_row_duplicates": 0,
            "event_key_duplicates": 0,
            "episode_key_duplicates": 0,
            "near_geotemporal_duplicates": 0,
            "duplicate_event_groups": [],
        }

    comparable_cols = [c for c in df.columns if c != "raw_index"]
    exact_mask = df.duplicated(subset=comparable_cols, keep="first")
    exact_duplicates = int(exact_mask.sum())

    # Primary business key: (eventtype, eventid)
    event_key_cols = ["eventtype", "eventid"]
    event_key_mask = df.duplicated(subset=event_key_cols, keep=False)
    extra_event_key_rows = int(df.duplicated(subset=event_key_cols, keep="first").sum())

    duplicate_groups: list[dict[str, Any]] = []
    if event_key_mask.any():
        dup_df = df.loc[event_key_mask].copy()
        for (etype, eid), grp in dup_df.groupby(event_key_cols, dropna=False):
            duplicate_groups.append(
                {
                    "eventtype": str(etype),
                    "eventid": str(eid),
                    "occurrences": int(len(grp)),
                    "alert_levels_observed": sorted({str(x) for x in grp["alertlevel"].dropna()}),
                    "episode_ids_observed": sorted({str(x) for x in grp["episodeid"].dropna()}),
                    "name": str(grp["name"].dropna().iloc[0]) if grp["name"].notna().any() else None,
                }
            )
        duplicate_groups.sort(key=lambda item: (-item["occurrences"], item["eventtype"], item["eventid"]))

    # Episode-level key: (eventtype, eventid, episodeid)
    episode_key_cols = ["eventtype", "eventid", "episodeid"]
    extra_episode_rows = int(df.duplicated(subset=episode_key_cols, keep="first").sum())

    # Near-duplicates: distinct eventids sharing hazard, calendar start date, and ~1km coordinate bucket
    dedup_events = df.drop_duplicates(subset=event_key_cols, keep="first").copy()
    dedup_events["_from_day"] = pd.to_datetime(dedup_events["fromdate"], errors="coerce", utc=True).dt.strftime("%Y-%m-%d")
    dedup_events["_lat_r2"] = pd.to_numeric(dedup_events["latitude"], errors="coerce").round(2)
    dedup_events["_lon_r2"] = pd.to_numeric(dedup_events["longitude"], errors="coerce").round(2)
    near_cols = ["eventtype", "_from_day", "_lat_r2", "_lon_r2"]
    near_mask = dedup_events.duplicated(subset=near_cols, keep="first") & dedup_events["_from_day"].notna()
    near_geotemporal_duplicates = int(near_mask.sum())

    return {
        "total_rows": total_rows,
        "unique_event_keys": int(df.drop_duplicates(subset=event_key_cols).shape[0]),
        "exact_row_duplicates": exact_duplicates,
        "event_key_duplicates": extra_event_key_rows,
        "episode_key_duplicates": extra_episode_rows,
        "near_geotemporal_duplicates": near_geotemporal_duplicates,
        "duplicate_event_groups": duplicate_groups,
    }
