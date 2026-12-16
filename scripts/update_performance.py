"""Persist scanner picks once and settle them from confirmed PitchAPI results.

A pick is settled only after the provider reports a terminal match status.
BTTS uses the final score; first-half and late-goal picks additionally require
a successfully retrieved event list. Missing data remains pending, never lost.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

import httpx

API = os.getenv("PITCHAPI_BASE_URL", "https://api.pitchapi.dev/v1").rstrip("/")
KEY = os.getenv("PITCHAPI_API_KEY", "")
TERMINAL = {
    "finished", "complete", "completed", "full_time", "ft", "ended",
    "after_extra_time", "after_penalties",
}


def unwrap(obj: Any) -> dict:
    """Unwrap common provider envelopes without discarding match fields."""
    for _ in range(5):
        if not isinstance(obj, dict):
            return {}
        for key in ("data", "match", "result", "response"):
            nested = obj.get(key)
            if isinstance(nested, dict):
                obj = nested
                break
        else:
            return obj
    return obj if isinstance(obj, dict) else {}


def first_number(obj: Any, keys: tuple[str, ...]) -> int | None:
    if not isinstance(obj, dict):
        return None
    for key in keys:
        value = obj.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
    return None


def score_pair(match: dict) -> tuple[int, int] | None:
    """Accept PitchAPI's top-level score_home/score_away and nested variants."""
    candidates = [
        match,
        match.get("score"),
        match.get("scores"),
        match.get("result"),
    ]
    home_keys = (
        "score_home", "home_score", "home_goals", "home",
        "localteam_score", "local_score",
    )
    away_keys = (
        "score_away", "away_score", "away_goals", "away",
        "visitorteam_score", "awayteam_score", "visitor_score",
    )
    for candidate in candidates:
        home = first_number(candidate, home_keys)
        away = first_number(candidate, away_keys)
        if home is not None and away is not None:
            return home, away
    return None


def events_list(payload: Any) -> list | None:
    """Return [] for a valid empty event list and None when data is unavailable."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("events", "data", "result", "results", "response"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                found = events_list(value)
                if found is not None:
                    return found
    return None


def goal_times(payload: Any) -> list[tuple[int, int]] | None:
    """Return goal times as (minute, stoppage minute), preserving 90+ time."""
    events = events_list(payload)
    if events is None:
        return None
    found = []
    for event in events:
        if not isinstance(event, dict):
            continue
        event_type = str(
            event.get("type") or event.get("event_type") or event.get("name") or ""
        ).lower()
        if "goal" not in event_type:
            continue
        if any(token in event_type for token in ("disallow", "cancel", "var overturned")):
            continue
        raw_minute = event.get("minute", event.get("time", event.get("elapsed")))
        if isinstance(raw_minute, dict):
            raw_minute = raw_minute.get("elapsed") or raw_minute.get("minute")
        try:
            minute_text = str(raw_minute).strip()
            if "+" in minute_text:
                base, added = minute_text.split("+", 1)
                minute = int(base.strip())
                stoppage = int(added.strip())
            else:
                minute = int(minute_text)
                stoppage = int(event.get("minute_added") or 0)
            if minute < 0 or stoppage < 0:
                continue
        except (TypeError, ValueError):
            continue
        found.append((minute, stoppage))
    return found


def goal_minutes(payload: Any) -> list[int] | None:
    """Backward-compatible base-minute view for the performance ledger."""
    times = goal_times(payload)
    return None if times is None else [minute for minute, _added in times]


def outcome(entry: dict, match_payload: Any, events_payload: Any) -> dict | None:
    match = unwrap(match_payload)
    status = str(match.get("status") or match.get("state") or "").lower()
    status = status.replace(" ", "_").replace("-", "_")
    if status not in TERMINAL and not any(
        token in status for token in ("finished", "full_time", "completed")
    ):
        return None

    pair = score_pair(match)
    if pair is None:
        return None

    scanner = entry.get("scanner")
    home_score, away_score = pair

    if scanner == "BTTS":
        minutes = []
        times = []
        won = home_score > 0 and away_score > 0
    elif scanner == "First Half Goal":
        times = goal_times(events_payload)
        if times is None:
            return None
        minutes = [minute for minute, _added in times]
        # 45+ stoppage time still belongs to the first half.
        won = any(1 <= minute <= 45 for minute, _added in times)
    elif scanner == "Late Goal":
        times = goal_times(events_payload)
        if times is None:
            return None
        minutes = [minute for minute, _added in times]
        if entry.get("prediction_type") == "pre_match":
            won = any(minute >= 75 for minute, _added in times)
        else:
            # Preserve stoppage time: 90+2 is later than a pick made at 90'.
            cutoff = max(75, int(entry.get("minute") or 75))
            won = any((minute, added) > (cutoff, 0) for minute, added in times)
    else:
        return None

    return {
        "status": "won" if won else "lost",
        "settled_at": datetime.now(timezone.utc).isoformat(),
        "final_score": {"home": home_score, "away": away_score},
        "goal_minutes": minutes,
        "goal_times": [
            {"minute": minute, "minute_added": added}
            for minute, added in times
        ],
    }


def _load_database(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("Performance database must be a JSON object")
    except (FileNotFoundError, json.JSONDecodeError):
        data = {"version": 1, "updated_at": None, "selections": []}
    if not isinstance(data.get("selections"), list):
        data["selections"] = []
    return data


def _append_new_selections(scan: dict, records: list) -> None:
    known = {
        (str(row.get("match_id")), row.get("scanner"))
        for row in records if isinstance(row, dict)
    }
    for item in scan.get("selections", []):
        if not isinstance(item, dict):
            continue
        for scanner, result in (item.get("scanners") or {}).items():
            if not isinstance(result, dict) or not result.get("selected"):
                continue
            key = (str(item.get("match_id")), scanner)
            if key in known:
                continue
            records.append({
                "match_id": item.get("match_id"),
                "scanner": scanner,
                "league": item.get("league"),
                "home_team": item.get("home_team"),
                "away_team": item.get("away_team"),
                "kickoff_datetime_utc": item.get("kickoff_datetime_utc") or item.get("date"),
                "selected_at": scan.get("generated_at"),
                "score": result.get("score"),
                "unit": result.get("unit"),
                "prediction_type": result.get("prediction_type"),
                "minute": result.get("minute"),
                "threshold": result.get("threshold", 75),
                "status": "pending",
            })
            known.add(key)


def _settle_pending(records: list) -> None:
    if not KEY:
        print("PITCHAPI_API_KEY absent: new picks saved as pending; no results settled.")
        return
    headers = {"X-API-KEY": KEY, "Accept": "application/json"}
    with httpx.Client(timeout=20, headers=headers) as client:
        for entry in records:
            if not isinstance(entry, dict) or entry.get("status") != "pending":
                continue
            match_id = entry.get("match_id")
            if not match_id:
                continue
            try:
                match_response = client.get(f"{API}/matches/{match_id}")
                match_response.raise_for_status()
                match = match_response.json()
                events = []
                if entry.get("scanner") != "BTTS":
                    events_response = client.get(f"{API}/matches/{match_id}/events")
                    events_response.raise_for_status()
                    events = events_response.json()
                settled = outcome(entry, match, events)
                if settled:
                    entry.update(settled)
            except (httpx.HTTPError, ValueError):
                # Provider/network errors do not count as a loss.
                continue


def _summary(records: list) -> dict:
    summary = {}
    for scanner in ("BTTS", "First Half Goal", "Late Goal"):
        rows = [row for row in records if isinstance(row, dict) and row.get("scanner") == scanner]
        won = sum(row.get("status") == "won" for row in rows)
        lost = sum(row.get("status") == "lost" for row in rows)
        pending = sum(row.get("status") == "pending" for row in rows)
        decided = won + lost
        summary[scanner] = {
            "won": won,
            "lost": lost,
            "pending": pending,
            "decided": decided,
            "success_rate": round(100 * won / decided, 2) if decided else None,
        }
    return summary


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: update_performance.py latest_scan.json performance.json")
    with open(sys.argv[1], encoding="utf-8") as file:
        scan = json.load(file)
    if not isinstance(scan, dict):
        raise SystemExit("Latest scan must be a JSON object.")

    database_path = sys.argv[2]
    database = _load_database(database_path)
    records = database["selections"]
    _append_new_selections(scan, records)
    _settle_pending(records)

    database["updated_at"] = datetime.now(timezone.utc).isoformat()
    database["summary"] = _summary(records)
    with open(database_path, "w", encoding="utf-8") as file:
        json.dump(database, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
