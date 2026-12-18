"""Persist scanner picks once and settle them from confirmed PitchAPI results.

A pick is settled only after the provider reports a terminal match status.
BTTS uses the final score; first-half and late-goal picks additionally require
a successfully retrieved event list. Missing data remains pending, never lost.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.historical_stats import reconcile_goal_events
from app.prospective_audit import live_goal_after_observation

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
        raw_events = events_list(events_payload)
        home_team = match.get("home_team") or {}
        away_team = match.get("away_team") or {}
        home_id = home_team.get("id") if isinstance(home_team, dict) else match.get("home_team_id")
        away_id = away_team.get("id") if isinstance(away_team, dict) else match.get("away_team_id")
        valid_events = reconcile_goal_events(raw_events, home_score, away_score, home_id, away_id)
        if valid_events is None:
            return None
        times = goal_times(valid_events)
        if times is None:
            return None
        minutes = [minute for minute, _added in times]
        # 45+ stoppage time still belongs to the first half.
        won = any(1 <= minute <= 45 for minute, _added in times)
    elif scanner in {"Late Goal", "Late Goal Timing"}:
        raw_events = events_list(events_payload)
        home_team = match.get("home_team") or {}
        away_team = match.get("away_team") or {}
        home_id = home_team.get("id") if isinstance(home_team, dict) else match.get("home_team_id")
        away_id = away_team.get("id") if isinstance(away_team, dict) else match.get("away_team_id")
        valid_events = reconcile_goal_events(raw_events, home_score, away_score, home_id, away_id)
        if valid_events is None:
            return None
        times = goal_times(valid_events)
        if times is None:
            return None
        minutes = [minute for minute, _added in times]
        if entry.get("prediction_type") == "pre_match":
            won = any(minute >= 75 for minute, _added in times)
        else:
            snapshot = entry.get("model_snapshot") or {}
            if snapshot.get("observed_at"):
                # New observations have evidence of the live score and clock.
                # If incomplete or inconsistent, leave pending rather than
                # crediting a goal that may have occurred before observation.
                won = live_goal_after_observation(
                    snapshot.get("observed_score"), entry.get("minute"),
                    snapshot.get("stoppage_time_elapsed"), (home_score, away_score), times
                )
                if won is None:
                    return None
            else:
                # Legacy records lack the actual observed scoreboard. The
                # raw journal is retained but excluded from the strict audit.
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
        data = {"version": 1, "updated_at": None, "selections": [], "evaluations": [], "model_snapshots": []}
    if not isinstance(data.get("selections"), list):
        data["selections"] = []
    if not isinstance(data.get("evaluations"), list):
        data["evaluations"] = []
    if not isinstance(data.get("model_snapshots"), list):
        data["model_snapshots"] = []
    return data


def _decimal_odds(result: dict) -> float | None:
    """Accept only an explicitly supplied decimal price; never infer odds."""
    raw = result.get("decimal_odds", result.get("odds_decimal"))
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if 1.01 <= value <= 1000 else None


def _selection_identity(match_id: Any, scanner: str, result: dict) -> tuple:
    """Identify a distinct entry, not merely a match/market pair.

    A pre-match Late Goal pick and a later live 75+ pick are separate decisions.
    Live entries are keyed by the minute at which the signal was captured, so
    rerunning the same scan cannot duplicate a pick at the same match minute.
    Older ledger rows without this metadata retain their historical identity.
    """
    prediction_type = result.get("prediction_type")
    minute = result.get("minute") if prediction_type in {"live_75_plus", "live_timing"} else None
    return (str(match_id), scanner, prediction_type or "default", minute)


def _model_snapshot_fields(item: dict, scanner: str, result: dict) -> dict:
    """Capture the exact model version, inputs and quality context used for a score."""
    scanner_inputs = item.get("scanner_inputs")
    inputs = scanner_inputs.get(scanner) if isinstance(scanner_inputs, dict) else None
    if inputs is None and scanner == "BTTS" and isinstance(item.get("model_inputs"), dict):
        # Compatibility with scan payloads generated before scanner_inputs existed.
        inputs = item["model_inputs"]
    snapshot = {
        "inputs": inputs,
        "data_quality": item.get("data_quality"),
        "history_sample": item.get("history_sample"),
        "method": result.get("method"),
        "breakdown": result.get("breakdown"),
        "signal_conflicts": result.get("signal_conflicts"),
        "experimental": result.get("experimental"),
        "observed_at": result.get("observed_at"),
        "observed_score": result.get("observed_score"),
        "stoppage_time_elapsed": result.get("stoppage_time_elapsed"),
        "stoppage_time_total": result.get("stoppage_time_total"),
        "odds_included": result.get("odds_included"),
    }
    snapshot = {key: value for key, value in snapshot.items() if value is not None}
    fields = {}
    if result.get("model_version"):
        fields["model_version"] = result["model_version"]
    if snapshot:
        fields["model_snapshot"] = snapshot
    return fields


def _model_snapshot_identity(match_id: Any, scanner: str, result: dict) -> tuple:
    prediction_type = result.get("prediction_type") or "default"
    minute = result.get("minute") if prediction_type in {"live_75_plus", "live_timing"} else None
    return (str(match_id), scanner, result.get("model_version"), prediction_type, minute)


def _append_new_model_snapshots(scan: dict, snapshots: list, audit_log: list | None = None) -> None:
    """Append one immutable input snapshot per match, market, model version and live minute."""
    known = {
        _model_snapshot_identity(row.get("match_id"), row.get("scanner"), row)
        for row in snapshots
        if isinstance(row, dict) and row.get("match_id") and row.get("scanner") and row.get("model_version")
    }
    for item in scan.get("all_matches", []):
        if not isinstance(item, dict) or not item.get("match_id"):
            continue
        for scanner, result in (item.get("scanners") or {}).items():
            if not isinstance(result, dict) or not result.get("model_version"):
                continue
            key = _model_snapshot_identity(item["match_id"], scanner, result)
            if key in known:
                continue
            fields = _model_snapshot_fields(item, scanner, result)
            snapshot = {
                "match_id": str(item["match_id"]),
                "scanner": scanner,
                "model_version": result["model_version"],
                "prediction_type": result.get("prediction_type"),
                "minute": result.get("minute"),
                "evaluated_at": scan.get("generated_at"),
                "observed_at": result.get("observed_at"),
                "observed_score": result.get("observed_score"),
                "stoppage_time_elapsed": result.get("stoppage_time_elapsed"),
                "kickoff_datetime_utc": item.get("kickoff_datetime_utc"),
                "score": result.get("score"),
                "unit": result.get("unit"),
                "threshold": result.get("threshold", 75),
                "selected": result.get("selected") is True,
                "inputs": (fields.get("model_snapshot") or {}).get("inputs"),
                "model_snapshot": fields.get("model_snapshot") or {},
            }
            snapshots.append(snapshot)
            known.add(key)
            if audit_log is not None:
                quality = item.get("data_quality") if isinstance(item.get("data_quality"), dict) else {}
                history = item.get("history_sample") if isinstance(item.get("history_sample"), dict) else {}
                audit_log.append({
                    "event": "model_snapshot_recorded",
                    "at": scan.get("generated_at"),
                    "match_id": str(item["match_id"]),
                    "scanner": scanner,
                    "model_version": result["model_version"],
                    "score": result.get("score"),
                    "selected": result.get("selected") is True,
                    "data_quality_score": quality.get("score"),
                    "event_coverage_percent": history.get("event_coverage_percent"),
                })


def _model_snapshot_summary(snapshots: list) -> dict:
    grouped = {}
    for row in snapshots:
        if not isinstance(row, dict) or not row.get("scanner") or not row.get("model_version"):
            continue
        key = (row["scanner"], row["model_version"])
        bucket = grouped.setdefault(key, {
            "snapshots": 0, "selected": 0, "below_threshold": 0,
            "latest_evaluated_at": None,
        })
        bucket["snapshots"] += 1
        bucket["selected"] += int(row.get("selected") is True)
        bucket["below_threshold"] += int(row.get("selected") is not True)
        at = row.get("evaluated_at")
        if at and (bucket["latest_evaluated_at"] is None or str(at) > str(bucket["latest_evaluated_at"])):
            bucket["latest_evaluated_at"] = at
    return {
        market: {
            version: metrics
            for (group_market, version), metrics in grouped.items()
            if group_market == market
        }
        for market in sorted({market for market, _version in grouped})
    }


def _append_new_selections(scan: dict, records: list, audit_log: list | None = None) -> None:
    known = set()
    for row in records:
        if not isinstance(row, dict) or not row.get("match_id"):
            continue
        scanner = row.get("scanner")
        if not scanner:
            continue
        known.add(_selection_identity(row["match_id"], scanner, row))
    for item in scan.get("selections", []):
        if not isinstance(item, dict) or not item.get("match_id"):
            # A missing provider ID makes reliable de-duplication and settlement impossible.
            continue
        for scanner, result in (item.get("scanners") or {}).items():
            if not isinstance(result, dict) or not result.get("selected"):
                continue
            key = _selection_identity(item["match_id"], scanner, result)
            if key in known:
                continue
            odds = _decimal_odds(result)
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
                "decimal_odds": odds,
                "stake_units": 1.0 if odds is not None else None,
                **_model_snapshot_fields(item, scanner, result),
                "status": "pending",
            })
            known.add(key)
            if audit_log is not None:
                audit_log.append({
                    "event": "selection_recorded",
                    "at": scan.get("generated_at"),
                    "match_id": str(item.get("match_id")),
                    "scanner": scanner,
                    "prediction_type": result.get("prediction_type"),
                    "minute": result.get("minute"),
                    "score": result.get("score"),
                    "unit": result.get("unit"),
                    "model_version": result.get("model_version"),
                    "data_quality_score": (item.get("data_quality") if isinstance(item.get("data_quality"), dict) else {}).get("score"),
                    "event_coverage_percent": (item.get("history_sample") if isinstance(item.get("history_sample"), dict) else {}).get("event_coverage_percent"),
                })



def _evaluation_identity(match_id: Any, scanner: str, result: dict) -> tuple:
    prediction_type = result.get("prediction_type")
    minute = result.get("minute") if prediction_type in {"live_75_plus", "live_timing"} else None
    return (str(match_id), scanner, prediction_type or "default", minute)


def _append_new_evaluations(scan: dict, evaluations: list, audit_log: list | None = None) -> None:
    """Persist every scored market, including below-threshold decisions, once."""
    known = {
        _evaluation_identity(row.get("match_id"), row.get("scanner"), row)
        for row in evaluations
        if isinstance(row, dict) and row.get("match_id") and row.get("scanner")
    }
    for item in scan.get("all_matches", []):
        if not isinstance(item, dict) or not item.get("match_id"):
            continue
        for scanner, result in (item.get("scanners") or {}).items():
            if not isinstance(result, dict):
                continue
            key = _evaluation_identity(item["match_id"], scanner, result)
            if key in known:
                continue
            evaluations.append({
                "match_id": str(item["match_id"]),
                "scanner": scanner,
                "league": item.get("league"),
                "home_team": item.get("home_team"),
                "away_team": item.get("away_team"),
                "kickoff_datetime_utc": item.get("kickoff_datetime_utc") or item.get("date"),
                "evaluated_at": scan.get("generated_at"),
                "score": result.get("score"),
                "unit": result.get("unit"),
                "threshold": result.get("threshold", 75),
                "selected": result.get("selected") is True,
                "prediction_type": result.get("prediction_type"),
                "minute": result.get("minute"),
                **_model_snapshot_fields(item, scanner, result),
                "status": "pending",
                "market_outcome": None,
            })
            known.add(key)
            if audit_log is not None:
                audit_log.append({
                    "event": "market_evaluated",
                    "at": scan.get("generated_at"),
                    "match_id": str(item["match_id"]),
                    "scanner": scanner,
                    "selected": result.get("selected") is True,
                    "score": result.get("score"),
                    "threshold": result.get("threshold", 75),
                    "model_version": result.get("model_version"),
                    "data_quality_score": (item.get("data_quality") or {}).get("score"),
                    "event_coverage_percent": (item.get("history_sample") or {}).get("event_coverage_percent"),
                })


def _settle_evaluations(records: list, audit_log: list | None = None, limit: int = 40) -> None:
    """Settle a bounded number of unique fixtures per run; rejected picks count too."""
    if not KEY:
        return
    headers = {"X-API-KEY": KEY, "Accept": "application/json"}
    now = datetime.now(timezone.utc)
    processed = 0
    with httpx.Client(timeout=20, headers=headers) as client:
        for match_id in dict.fromkeys(
            str(row.get("match_id")) for row in records
            if isinstance(row, dict) and row.get("status") == "pending" and row.get("match_id")
        ):
            if processed >= limit:
                break
            rows = [
                row for row in records
                if isinstance(row, dict) and str(row.get("match_id")) == match_id
                and row.get("status") == "pending"
            ]
            eligible = [row for row in rows if _should_check_pending(row, now)]
            if not eligible:
                continue
            processed += 1
            checked_at = now.isoformat()
            for row in eligible:
                row["last_checked_at"] = checked_at
            try:
                match_response = client.get(f"{API}/matches/{match_id}")
                match_response.raise_for_status()
                match_payload = match_response.json()
                needs_events = any(row.get("scanner") != "BTTS" for row in eligible)
                events_payload = []
                if needs_events:
                    try:
                        events_response = client.get(f"{API}/matches/{match_id}/events")
                        events_response.raise_for_status()
                        events_payload = events_response.json()
                    except httpx.HTTPError:
                        # BTTS can still be settled from the final score; event markets stay pending.
                        events_payload = None
                for row in eligible:
                    settled = outcome(row, match_payload, events_payload)
                    if not settled:
                        continue
                    row.update({
                        "status": "settled",
                        "market_outcome": settled["status"],
                        "settled_at": settled["settled_at"],
                        "final_score": settled["final_score"],
                        "goal_times": settled.get("goal_times", []),
                    })
                    if audit_log is not None:
                        audit_log.append({
                            "event": "market_evaluation_settled",
                            "at": settled["settled_at"],
                            "match_id": match_id,
                            "scanner": row.get("scanner"),
                            "selected": row.get("selected") is True,
                            "market_outcome": settled["status"],
                        })
            except (httpx.HTTPError, ValueError):
                # Missing provider data is not a negative result; retry after the throttle window.
                continue


def _reconcile_legacy_selected_evaluations(selections: list, evaluations: list, audit_log: list | None = None) -> int:
    """Backfill selected picks created before the all-market evaluation ledger existed.

    This preserves provenance and never overwrites a newer evaluation or its outcome.
    """
    known = {
        _evaluation_identity(row.get("match_id"), row.get("scanner"), row)
        for row in evaluations
        if isinstance(row, dict) and row.get("match_id") and row.get("scanner")
        and row.get("selected") is True
    }
    added = 0
    for selection in selections:
        if not isinstance(selection, dict) or selection.get("selected") is False:
            continue
        match_id = selection.get("match_id")
        scanner = selection.get("scanner")
        if not match_id or not scanner:
            continue
        key = _evaluation_identity(match_id, scanner, selection)
        if key in known:
            continue
        legacy_status = selection.get("status", "pending")
        market_outcome = legacy_status if legacy_status in {"won", "lost"} else None
        row = {
            "match_id": str(match_id),
            "scanner": scanner,
            "league": selection.get("league"),
            "home_team": selection.get("home_team"),
            "away_team": selection.get("away_team"),
            "kickoff_datetime_utc": selection.get("kickoff_datetime_utc") or selection.get("date"),
            "evaluated_at": selection.get("selected_at") or selection.get("evaluated_at"),
            "score": selection.get("score"),
            "unit": selection.get("unit"),
            "threshold": selection.get("threshold", 75),
            "selected": True,
            "prediction_type": selection.get("prediction_type"),
            "minute": selection.get("minute"),
            "model_version": selection.get("model_version"),
            "status": "settled" if market_outcome else "pending",
            "market_outcome": market_outcome,
            "final_score": selection.get("final_score"),
            "settled_at": selection.get("settled_at"),
            "evaluation_source": "legacy_selection_backfill",
        }
        evaluations.append(row)
        known.add(key)
        added += 1
        if audit_log is not None:
            audit_log.append({
                "event": "legacy_selection_reconciled",
                "at": row.get("evaluated_at"),
                "match_id": str(match_id),
                "scanner": scanner,
                "market_outcome": market_outcome,
            })
    return added


def _evaluation_summary(evaluations: list) -> dict:
    output = {}
    for scanner in ("BTTS", "First Half Goal", "Late Goal", "Late Goal Timing"):
        rows = [row for row in evaluations if isinstance(row, dict) and row.get("scanner") == scanner]
        selected = [row for row in rows if row.get("selected") is True]
        rejected = [row for row in rows if row.get("selected") is not True]
        def counts(group: list) -> dict:
            won = sum(row.get("market_outcome") == "won" for row in group)
            lost = sum(row.get("market_outcome") == "lost" for row in group)
            decided = won + lost
            return {
                "won": won,
                "lost": lost,
                "pending": sum(row.get("status") != "settled" for row in group),
                "decided": decided,
                "success_rate": round(100 * won / decided, 2) if decided else None,
            }
        output[scanner] = {
            "evaluated": len(rows),
            "selected": len(selected),
            "below_threshold": len(rejected),
            "selected_outcomes": counts(selected),
            "below_threshold_outcomes": counts(rejected),
        }
    return output


def _should_check_pending(entry: dict, now: datetime | None = None) -> bool:
    """Avoid polling future fixtures and throttle unresolved result lookups."""
    now = now or datetime.now(timezone.utc)
    last_checked = entry.get("last_checked_at")
    if last_checked:
        try:
            checked_at = datetime.fromisoformat(str(last_checked).replace("Z", "+00:00"))
            if checked_at.tzinfo is None:
                checked_at = checked_at.replace(tzinfo=timezone.utc)
            if now - checked_at < timedelta(hours=2):
                return False
        except ValueError:
            pass
    kickoff = entry.get("kickoff_datetime_utc")
    if kickoff:
        try:
            kickoff_at = datetime.fromisoformat(str(kickoff).replace("Z", "+00:00"))
            if kickoff_at.tzinfo is None:
                kickoff_at = kickoff_at.replace(tzinfo=timezone.utc)
            if now < kickoff_at + timedelta(minutes=150):
                return False
        except ValueError:
            # Unknown kickoff is allowed through the normal provider-status check.
            pass
    return True


def _settle_pending(records: list, audit_log: list | None = None) -> None:
    if not KEY:
        print("PITCHAPI_API_KEY absent: new picks saved as pending; no results settled.")
        return
    headers = {"X-API-KEY": KEY, "Accept": "application/json"}
    with httpx.Client(timeout=20, headers=headers) as client:
        for entry in records:
            if not isinstance(entry, dict) or entry.get("status") != "pending":
                continue
            match_id = entry.get("match_id")
            if not match_id or not _should_check_pending(entry):
                continue
            entry["last_checked_at"] = datetime.now(timezone.utc).isoformat()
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
                    previous_status = entry.get("status", "pending")
                    entry.update(settled)
                    if audit_log is not None:
                        audit_log.append({
                            "event": "selection_settled",
                            "at": settled.get("settled_at"),
                            "match_id": str(match_id),
                            "scanner": entry.get("scanner"),
                            "from_status": previous_status,
                            "to_status": settled.get("status"),
                            "final_score": settled.get("final_score"),
                        })
            except (httpx.HTTPError, ValueError):
                # Provider/network errors do not count as a loss.
                continue


def _summary(records: list) -> dict:
    summary = {}
    for scanner in ("BTTS", "First Half Goal", "Late Goal", "Late Goal Timing"):
        rows = [row for row in records if isinstance(row, dict) and row.get("scanner") == scanner]
        won = sum(row.get("status") == "won" for row in rows)
        lost = sum(row.get("status") == "lost" for row in rows)
        pending = sum(row.get("status") == "pending" for row in rows)
        decided = won + lost
        priced = [
            row for row in rows
            if row.get("status") in {"won", "lost"}
            and isinstance(row.get("decimal_odds"), (int, float))
            and row.get("decimal_odds") > 1
        ]
        all_decided_priced = len(priced) == decided and decided > 0
        net_units = sum(
            (float(row["decimal_odds"]) - 1.0) if row.get("status") == "won" else -1.0
            for row in priced
        )
        summary[scanner] = {
            "won": won,
            "lost": lost,
            "pending": pending,
            "decided": decided,
            "success_rate": round(100 * won / decided, 2) if decided else None,
            "odds_covered": len(priced),
            "odds_coverage_percent": round(100 * len(priced) / decided, 2) if decided else 0.0,
            "net_units": round(net_units, 3) if priced else None,
            "roi_percent": round(100 * net_units / decided, 2) if all_decided_priced else None,
            "roi_status": (
                "available" if all_decided_priced
                else "no_decided_picks" if decided == 0
                else "missing_odds"
            ),
        }
    return summary


def _seed_legacy_audit(records: list, audit_log: list) -> None:
    """One-time, explicitly labelled import of picks predating the audit log."""
    if audit_log:
        return
    for row in records:
        if not isinstance(row, dict):
            continue
        audit_log.append({
            "event": "legacy_selection_imported",
            "at": row.get("selected_at"),
            "match_id": str(row.get("match_id") or ""),
            "scanner": row.get("scanner"),
            "score": row.get("score"),
            "unit": row.get("unit"),
            "current_status_at_import": row.get("status", "pending"),
        })


def _league_summary(records: list) -> dict:
    """League/market results based only on settled selections."""
    grouped = {}
    for row in records:
        if not isinstance(row, dict) or row.get("status") not in {"won", "lost"}:
            continue
        league = str(row.get("league") or "Championnat inconnu")
        scanner = str(row.get("scanner") or "Unknown")
        bucket = grouped.setdefault(league, {}).setdefault(scanner, {"won": 0, "lost": 0})
        bucket[row["status"]] += 1
    output = {}
    for league, markets in grouped.items():
        output[league] = {}
        for scanner, counts in markets.items():
            decided = counts["won"] + counts["lost"]
            output[league][scanner] = {
                **counts,
                "decided": decided,
                "success_rate": round(100 * counts["won"] / decided, 2) if decided else None,
            }
    return output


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
    audit_log = database.setdefault("audit_log", [])
    if not isinstance(audit_log, list):
        audit_log = []
        database["audit_log"] = audit_log
    _seed_legacy_audit(records, audit_log)
    _append_new_selections(scan, records, audit_log)
    _settle_pending(records, audit_log)
    evaluations = database["evaluations"]
    _append_new_evaluations(scan, evaluations, audit_log)
    _reconcile_legacy_selected_evaluations(records, evaluations, audit_log)
    _settle_evaluations(evaluations, audit_log)
    model_snapshots = database["model_snapshots"]
    _append_new_model_snapshots(scan, model_snapshots, audit_log)

    database["updated_at"] = datetime.now(timezone.utc).isoformat()
    database["summary"] = _summary(records)
    database["league_summary"] = _league_summary(records)
    database["evaluation_summary"] = _evaluation_summary(evaluations)
    database["model_snapshot_summary"] = _model_snapshot_summary(model_snapshots)
    with open(database_path, "w", encoding="utf-8") as file:
        json.dump(database, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
