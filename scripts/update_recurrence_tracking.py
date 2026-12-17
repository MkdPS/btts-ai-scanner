"""Refresh the durable global-recurrence watchlist on the scanner-results branch."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import httpx

from app.recurrence_tracking import merge_detections, settle_detections, summarize_tracking

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_PATH = ROOT / "data" / "matches_archive.json"
EVENTS_PATH = ROOT / "data" / "goal_events.json"


def read_json(path: Path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)



def has_valid_concordance(fixture: dict) -> bool:
    """Reject malformed/out-of-range scores without biasing the ledger toward 70+."""
    if not isinstance(fixture, dict):
        return False
    try:
        score = float(fixture.get("concordance_index"))
    except (TypeError, ValueError, OverflowError):
        return False
    return math.isfinite(score) and 0.0 <= score <= 100.0

def main():
    output = Path(os.getenv("RECURRENCE_TRACKING_OUTPUT", "recurrence_tracking.json"))
    base_url = os.getenv("RENDER_SCANNER_URL", "https://btts-ai-scanner.onrender.com").rstrip("/")
    if not base_url:
        raise SystemExit("RENDER_SCANNER_URL is required.")

    database = read_json(output, {"schema_version": 1, "selections": []})
    with httpx.Client(timeout=60.0) as client:
        response = client.get(
            f"{base_url}/api/recurrence/fixtures",
            params={"all_profiles": "true"},
        )
        response.raise_for_status()
        payload = response.json()
    if payload.get("status") != "ok" or not isinstance(payload.get("profiles"), list):
        raise RuntimeError("The all-profiles recurrence endpoint returned an invalid response.")
    fixtures = [
        fixture
        for profile in payload["profiles"]
        if isinstance(profile, dict) and profile.get("status") == "ok"
        for fixture in profile.get("fixtures", [])
        if has_valid_concordance(fixture)
    ]

    database = merge_detections(database, fixtures)
    archive = read_json(ARCHIVE_PATH, {})
    events = read_json(EVENTS_PATH, {})
    database = settle_detections(database, archive, events)
    summary = summarize_tracking(database)
    database["summary"] = summary["summary"]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(database, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Recurrence ledger updated: {len(database.get('selections', []))} detections; "
        f"{sum(row.get('status') in {'won', 'lost'} for row in database.get('selections', []))} settled."
    )


if __name__ == "__main__":
    main()
