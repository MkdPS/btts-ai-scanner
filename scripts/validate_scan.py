"""Fail closed on malformed or below-threshold scan selections."""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timedelta, timezone


ALLOWED = {"BTTS", "First Half Goal", "Late Goal", "Late Goal Timing"}


def validate(scan: dict) -> dict:
    if not isinstance(scan, dict):
        raise ValueError("Scan response must be a JSON object")
    if scan.get("status") not in {"ok", "history_missing"}:
        raise ValueError(f"Unexpected scan status: {scan.get('status')}")
    generated = scan.get("generated_at")
    if not generated:
        raise ValueError("Missing generated_at timestamp")
    timestamp = datetime.fromisoformat(str(generated).replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("generated_at must include a timezone")
    if timestamp > datetime.now(timezone.utc).replace(microsecond=0) + timedelta(minutes=5):
        raise ValueError("generated_at is implausibly in the future")

    selections = scan.get("selections", [])
    if not isinstance(selections, list):
        raise ValueError("selections must be a list")
    seen = set()
    validated = 0
    for match in selections:
        if not isinstance(match, dict) or not match.get("match_id"):
            raise ValueError("Every selected match must have a provider match_id")
        match_id = str(match["match_id"])
        scanners = match.get("scanners") or {}
        if not isinstance(scanners, dict) or not scanners:
            raise ValueError(f"Selection {match_id} has no scanner results")
        for scanner, result in scanners.items():
            if scanner not in ALLOWED or not isinstance(result, dict):
                raise ValueError(f"Unknown or malformed scanner result: {scanner}")
            key = (match_id, scanner)
            if key in seen:
                raise ValueError(f"Duplicate selection: {match_id}/{scanner}")
            seen.add(key)
            if result.get("selected") is not True:
                raise ValueError(f"Unselected result included: {match_id}/{scanner}")
            score = result.get("score")
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
                raise ValueError(f"Invalid score: {match_id}/{scanner}")
            if not 0 <= score <= 100:
                raise ValueError(f"Score outside 0-100: {match_id}/{scanner}")
            threshold = result.get("threshold", 75)
            if not isinstance(threshold, (int, float)) or score < threshold or threshold < 75:
                raise ValueError(f"Selection below required threshold: {match_id}/{scanner}")
            expected_unit = "percent" if scanner == "BTTS" else "points_out_of_100"
            if result.get("unit") != expected_unit:
                raise ValueError(f"Unexpected score unit for {scanner}: {result.get('unit')}")
            validated += 1

    declared = scan.get("selections_count")
    if declared is not None and declared != len(selections):
        raise ValueError("selections_count does not match the selections array")
    return {
        "status": "valid",
        "matches_checked": scan.get("matches_checked", 0),
        "selection_rows": len(selections),
        "market_selections_validated": validated,
        "generated_at": generated,
    }


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: validate_scan.py latest_scan.json")
    with open(sys.argv[1], encoding="utf-8") as file:
        scan = json.load(file)
    result = validate(scan)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
