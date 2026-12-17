"""Durable evaluation ledger for the independent global recurrence radar.

A detection is frozen at first observation. Outcomes are settled only from a
finished domestic-league match with a score-reconciled, verified goal-event list.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any

from .historical_stats import _credited_goal_team_ids, _goal_events, _minute, reconcile_goal_events

SCHEMA_VERSION = 1
TERMINAL_STATUSES = {"played", "finished", "full_time", "fulltime", "ft", "completed", "ended", "after_extra_time", "after_penalties", "penalties"}


def _utc_now(value: str | None = None) -> str:
    if value:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc).isoformat()
    return datetime.now(timezone.utc).isoformat()



def filter_qualified_fixtures(fixtures: list[dict], minimum_concordance: float = 70.0) -> list[dict]:
    """Keep only recurrence candidates with a numeric concordance at or above the floor."""
    qualified = []
    for fixture in fixtures:
        if not isinstance(fixture, dict):
            continue
        try:
            score = float(fixture.get("concordance_index"))
        except (TypeError, ValueError):
            continue
        if score >= minimum_concordance:
            qualified.append(fixture)
    return qualified


def detection_key(fixture: dict) -> str:
    return "|".join(str(fixture.get(key) or "") for key in ("match_id", "market", "window", "metric"))


def _terminal(match: dict) -> bool:
    raw = str(match.get("status") or "").strip().lower().replace("-", "_").replace(" ", "_")
    return raw in TERMINAL_STATUSES or any(token in raw for token in ("finished", "full_time", "completed"))


def merge_detections(database: dict | None, fixtures: list[dict], detected_at: str | None = None) -> dict:
    """Add new fixture detections without overwriting their original signal snapshot."""
    result = deepcopy(database) if isinstance(database, dict) else {}
    result.setdefault("schema_version", SCHEMA_VERSION)
    result.setdefault("generated_at", None)
    rows = result.setdefault("selections", [])
    if not isinstance(rows, list):
        rows = result["selections"] = []
    existing = {
        row.get("detection_key"): row
        for row in rows if isinstance(row, dict) and row.get("detection_key")
    }
    known = set(existing)
    timestamp = _utc_now(detected_at)
    for fixture in fixtures:
        if not isinstance(fixture, dict) or not fixture.get("match_id"):
            continue
        key = detection_key(fixture)
        if key in known:
            previous = existing[key]
            if previous.get("status") in {"pending", "awaiting_verification"}:
                for field in ("date", "kickoff_time_utc"):
                    if fixture.get(field):
                        previous[field] = fixture[field]
                if str(previous.get("result_reason") or "").startswith("Match absent from the verified archive"):
                    previous["status"] = "pending"
                    previous["result_reason"] = None
            continue
        row = dict(fixture)
        row.update({
            "detection_key": key,
            "detected_at": timestamp,
            "status": "pending",
            "outcome": None,
            "settled_at": None,
            "result_score": None,
            "result_reason": None,
        })
        rows.append(row)
        known.add(key)
    result["generated_at"] = timestamp
    return result


def settle_detections(database: dict, match_archive: dict, events_by_match: dict, settled_at: str | None = None) -> dict:
    """Settle pending recurrence records only when final score and events reconcile."""
    result = deepcopy(database)
    timestamp = _utc_now(settled_at)
    archive = match_archive if isinstance(match_archive, dict) else {}
    event_map = events_by_match if isinstance(events_by_match, dict) else {}
    for row in result.get("selections", []):
        if not isinstance(row, dict) or row.get("status") not in {"pending", "awaiting_verification"}:
            continue
        match = archive.get(str(row.get("match_id")))
        if not isinstance(match, dict):
            kickoff = row.get("kickoff_time_utc") or row.get("date")
            try:
                kickoff_at = datetime.fromisoformat(str(kickoff).replace("Z", "+00:00"))
                if kickoff_at.tzinfo is None:
                    kickoff_at = kickoff_at.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) - kickoff_at.astimezone(timezone.utc) > timedelta(hours=72):
                    row["status"] = "awaiting_verification"
                    row["result_reason"] = "Match absent from the verified archive after 72 hours; no loss inferred."
            except (TypeError, ValueError):
                pass
            continue
        if not _terminal(match):
            continue
        try:
            home_score, away_score = int(match.get("score_home")), int(match.get("score_away"))
        except (TypeError, ValueError):
            row["status"] = "awaiting_verification"
            row["result_reason"] = "Final score unavailable."
            continue
        raw_events = event_map.get(str(row.get("match_id")))
        if not isinstance(raw_events, list):
            row["status"] = "awaiting_verification"
            row["result_reason"] = "Verified goal-event history unavailable."
            continue
        home = match.get("home_team") or {}
        away = match.get("away_team") or {}
        home_id = str((home.get("id") if isinstance(home, dict) else None) or match.get("home_team_id") or "")
        away_id = str((away.get("id") if isinstance(away, dict) else None) or match.get("away_team_id") or "")
        if not home_id or not away_id:
            row["status"] = "awaiting_verification"
            row["result_reason"] = "Team identifiers unavailable."
            continue
        verified = reconcile_goal_events(raw_events, home_score, away_score, home_id, away_id)
        if verified is None:
            row["status"] = "awaiting_verification"
            row["result_reason"] = "Goal events do not reconcile with the final score."
            continue
        market = row.get("market")
        if market not in {"first_half", "late_goal"}:
            row["status"] = "awaiting_verification"
            row["result_reason"] = "Unknown recurrence market."
            continue
        boundary = 45 if market == "first_half" else 75
        goals = _goal_events(verified)
        if any(_minute(event) is None for event in goals):
            row["status"] = "awaiting_verification"
            row["result_reason"] = "At least one goal event has no verifiable minute."
            continue
        qualifying = [
            event for event in goals
            if (_minute(event) <= boundary if market == "first_half" else _minute(event) >= boundary)
        ]
        metric = row.get("metric")
        dominant = row.get("dominant_signal")
        if metric in {"scored_rate", "conceded_rate"}:
            all_attributed = _credited_goal_team_ids(goals, home_id, away_id)
            if any(team_id is None for _event, team_id in all_attributed):
                row["status"] = "awaiting_verification"
                row["result_reason"] = "At least one goal in the match cannot be attributed to a team; team-specific result withheld."
                continue
        if metric == "involvement_rate":
            success = bool(qualifying)
            outcome_description = "At least one verified goal in the target period."
        elif metric in {"scored_rate", "conceded_rate"}:
            if dominant not in {"Équipe à domicile", "Équipe à l'extérieur"}:
                row["status"] = "awaiting_verification"
                row["result_reason"] = "Dominant team signal is unavailable."
                continue
            if metric == "scored_rate":
                expected_team = home_id if dominant == "Équipe à domicile" else away_id
            else:
                expected_team = away_id if dominant == "Équipe à domicile" else home_id
            attributed = _credited_goal_team_ids(qualifying, home_id, away_id)
            if any(team_id is None for _event, team_id in attributed):
                row["status"] = "awaiting_verification"
                row["result_reason"] = "A goal in the target period cannot be attributed to a team."
                continue
            success = any(team_id == expected_team for _event, team_id in attributed)
            outcome_description = "The team indicated by the dominant signal scored in the target period."
        else:
            row["status"] = "awaiting_verification"
            row["result_reason"] = "Unknown recurrence metric."
            continue
        row.update({
            "status": "won" if success else "lost",
            "outcome": "yes" if success else "no",
            "settled_at": timestamp,
            "result_score": f"{home_score}-{away_score}",
            "result_reason": outcome_description if success else "The detected recurrence did not occur for the indicated team/period.",
            "verified_goal_events": len(goals),
        })
    result["generated_at"] = timestamp
    return result


def summarize_tracking(database: dict) -> dict:
    """Return honest totals; pending and unverified rows never enter success rate."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in database.get("selections", []) if isinstance(database, dict) else []:
        if isinstance(row, dict):
            groups[str(row.get("market") or "unknown")].append(row)
    summary = {}
    for market, rows in groups.items():
        won = sum(row.get("status") == "won" for row in rows)
        lost = sum(row.get("status") == "lost" for row in rows)
        pending = sum(row.get("status") == "pending" for row in rows)
        awaiting = sum(row.get("status") == "awaiting_verification" for row in rows)
        settled = won + lost
        summary[market] = {
            "detected": len(rows),
            "settled": settled,
            "won": won,
            "lost": lost,
            "pending": pending,
            "awaiting_verification": awaiting,
            "success_rate": round(won * 100.0 / settled, 1) if settled else None,
            "rate_basis": "verified_settled_matches_only",
        }
    return {"summary": summary, "selections": database.get("selections", []) if isinstance(database, dict) else []}
