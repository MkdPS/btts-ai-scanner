"""Persist every evaluated live Late Goal observation for prospective validation.

This archive deliberately stores selected and rejected predictions. It does not
infer a final outcome: outcome fields remain null until a separate, verified
result-resolution process is implemented.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def build_snapshots(scan: dict) -> list[dict]:
    if not isinstance(scan, dict) or scan.get("status") != "ok":
        raise ValueError("A successful scan object is required.")
    generated_at = scan.get("generated_at")
    if not isinstance(generated_at, str) or not generated_at.strip():
        raise ValueError("Scan generated_at timestamp is required.")

    matches = scan.get("all_matches")
    if not isinstance(matches, list):
        raise ValueError("Scan all_matches must be a list.")

    snapshots = []
    for match in matches:
        if not isinstance(match, dict) or match.get("match_id") is None:
            continue
        scanners = match.get("scanners")
        if not isinstance(scanners, dict):
            continue
        prediction = scanners.get("Late Goal")
        if not isinstance(prediction, dict):
            continue

        score = prediction.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 100:
            raise ValueError(f"Invalid Late Goal score for match {match.get('match_id')}.")
        if prediction.get("prediction_type") != "live_75_plus":
            raise ValueError("Late Goal observation is not marked as live_75_plus.")
        if prediction.get("unit") != "points_out_of_100":
            raise ValueError("Late Goal score unit is not points_out_of_100.")
        threshold = prediction.get("threshold", 75)
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or threshold < 75:
            raise ValueError("Late Goal threshold must be numeric and at least 75.")

        if not isinstance(prediction.get("selected"), bool):
            raise ValueError("Invalid Late Goal selection flag.")

        snapshots.append({
            "snapshot_id": f"{generated_at}|{match['match_id']}|{prediction.get('model_version', 'unknown')}",
            "scan_generated_at": generated_at,
            "match_id": str(match["match_id"]),
            "match_date": match.get("date"),
            "kickoff_datetime_utc": match.get("kickoff_datetime_utc"),
            "league": match.get("league"),
            "home_team": match.get("home_team"),
            "away_team": match.get("away_team"),
            "match_status": match.get("status"),
            "minute": prediction.get("minute"),
            "score": float(score),
            "selected": prediction.get("selected") is True and float(score) >= float(threshold),
            "threshold": float(threshold),
            "unit": "points_out_of_100",
            "prediction_type": "live_75_plus",
            "model_version": prediction.get("model_version"),
            "breakdown": prediction.get("breakdown"),
            "scanner_inputs": match.get("scanner_inputs", {}).get("Late Goal"),
            "data_quality": match.get("data_quality"),
            "final_score": None,
            "outcome": None,
            "outcome_verified": False,
        })
    return snapshots


def update_ledger(scan_path: Path, ledger_path: Path) -> dict:
    scan = load_json(scan_path, None)
    if not isinstance(scan, dict):
        raise ValueError("Scan JSON is missing or invalid.")
    snapshots = build_snapshots(scan)

    if ledger_path.exists():
        try:
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("Existing live prediction ledger is corrupt; refusing to overwrite it.") from exc
    else:
        ledger = {"version": 1, "snapshots": []}
    if not isinstance(ledger, dict) or not isinstance(ledger.get("snapshots", []), list):
        raise ValueError("Live prediction ledger has an invalid structure.")
    rows = ledger.setdefault("snapshots", [])
    existing = {
        row.get("snapshot_id")
        for row in rows
        if isinstance(row, dict) and row.get("snapshot_id")
    }
    added = 0
    for snapshot in snapshots:
        if snapshot["snapshot_id"] in existing:
            continue
        rows.append(snapshot)
        existing.add(snapshot["snapshot_id"])
        added += 1

    ledger["version"] = 1
    ledger["updated_at"] = scan["generated_at"]
    ledger["snapshots_count"] = len(rows)
    ledger["selected_snapshots_count"] = sum(
        1 for row in rows if isinstance(row, dict) and row.get("selected") is True
    )
    ledger["rejected_snapshots_count"] = sum(
        1 for row in rows if isinstance(row, dict) and row.get("selected") is False
    )
    ledger["outcomes_pending_count"] = sum(
        1 for row in rows if isinstance(row, dict) and row.get("outcome_verified") is not True
    )
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"snapshots_seen": len(snapshots), "snapshots_added": added, "snapshots_total": len(rows)}


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: update_live_predictions.py latest_scan.json live_goal_predictions.json")
    print(json.dumps(update_ledger(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False))


if __name__ == "__main__":
    main()
