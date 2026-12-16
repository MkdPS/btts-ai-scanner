"""Normalize PitchAPI match payloads into a stable, xG-free structure.

This module only reshapes data returned by PitchAPI. It does not estimate
historical rates or manufacture missing values.
"""
from __future__ import annotations

from typing import Any
import re


def _unwrap(payload: Any) -> Any:
    """Unwrap the common {data: ...} envelope without assuming one depth."""
    current = payload
    for _ in range(4):
        if isinstance(current, dict) and isinstance(current.get("data"), (dict, list)):
            current = current["data"]
        else:
            break
    return current


def _number(raw: Any) -> tuple[float | None, float | None]:
    """Return leading numeric value and optional parenthesized percentage."""
    if raw is None:
        return None, None
    text = str(raw).strip()
    match = re.search(r"-?\d+(?:[.,]\d+)?", text)
    if not match:
        return None, None
    value = float(match.group(0).replace(",", "."))
    pct_match = re.search(r"\((-?\d+(?:[.,]\d+)?)\s*%\)", text)
    percentage = (
        float(pct_match.group(1).replace(",", "."))
        if pct_match else None
    )
    return value, percentage


def _team_summary(team: Any) -> dict:
    if not isinstance(team, dict):
        return {}
    return {
        "id": team.get("id"),
        "name": team.get("name"),
    }


def normalize_match(match_payload: Any) -> dict:
    data = _unwrap(match_payload)
    if not isinstance(data, dict):
        data = {}
    league = data.get("league") or {}
    home = data.get("home_team") or {}
    away = data.get("away_team") or {}
    return {
        "id": data.get("id"),
        "date": data.get("date"),
        "time_utc": data.get("time_utc"),
        "status": data.get("status"),
        "league": {
            "id": league.get("id"),
            "name": league.get("name"),
        },
        "season": data.get("season"),
        "home_team": _team_summary(home),
        "away_team": _team_summary(away),
        "score": {
            "home": data.get("score_home"),
            "away": data.get("score_away"),
        },
        "round": data.get("round_name"),
    }


def normalize_advanced(advanced_payload: Any) -> dict:
    data = _unwrap(advanced_payload)
    teams = data.get("teams", []) if isinstance(data, dict) else []
    output = []
    # Deliberately whitelist non-xG metrics. No xG/xAG fields are passed on.
    allowed = {
        "actions", "passes", "pass_accuracy", "progressive_passes",
        "passes_into_box", "key_passes", "carries", "progressive_carries",
        "carries_into_final_third", "carries_into_box", "take_ons",
        "take_ons_won", "chances_created", "tackles", "interceptions",
        "blocks", "clearances", "duels_won", "aerials", "aerials_won",
        "ppda", "defensive_actions", "high_turnovers",
        "counterpress_regains_5s", "ball_recovery_time",
        "possession_pct", "field_tilt", "final_third_entries",
        "box_entries", "passes_per_sequence", "sequence_time",
        "direct_speed", "buildup_attacks", "direct_attacks",
    }
    for entry in teams if isinstance(teams, list) else []:
        if not isinstance(entry, dict):
            continue
        team = entry.get("team") or {}
        metrics = {}
        for section in (
            "passing", "carrying", "creation", "defending",
            "territory", "tempo",
        ):
            values = entry.get(section) or {}
            for key, value in values.items():
                if key in allowed:
                    metrics[key] = value
        for key in ("actions",):
            if key in entry:
                metrics[key] = entry[key]
        output.append({"team": _team_summary(team), "metrics": metrics})
    return {"teams": output}


def normalize_stats(stats_payload: Any) -> dict:
    data = _unwrap(stats_payload)
    periods = data.get("periods", []) if isinstance(data, dict) else []
    normalized_periods = {}
    for period in periods if isinstance(periods, list) else []:
        if not isinstance(period, dict):
            continue
        period_name = period.get("period")
        groups_out = {}
        for group in period.get("groups", []) or []:
            if not isinstance(group, dict):
                continue
            items_out = {}
            for item in group.get("items", []) or []:
                if not isinstance(item, dict):
                    continue
                key = item.get("key") or item.get("title")
                # Explicitly exclude expected-goals metrics, including aliases.
                searchable = f"{key or ''} {item.get('title') or ''}".lower()
                if "xg" in searchable or "expected goal" in searchable:
                    continue
                home_raw = item.get("home")
                away_raw = item.get("away")
                home_value, home_pct = _number(home_raw)
                away_value, away_pct = _number(away_raw)
                items_out[str(key)] = {
                    "title": item.get("title"),
                    "home_raw": home_raw,
                    "away_raw": away_raw,
                    "home_value": home_value,
                    "away_value": away_value,
                    "home_percentage": home_pct,
                    "away_percentage": away_pct,
                }
            group_name = group.get("group_name") or "Other"
            groups_out[group_name] = items_out
        normalized_periods[str(period_name)] = groups_out
    return {
        "home_team": _team_summary(data.get("home_team")),
        "away_team": _team_summary(data.get("away_team")),
        "periods": normalized_periods,
        "xg_used": False,
    }


def normalize_events(events_payload: Any) -> dict:
    data = _unwrap(events_payload)
    events = data.get("events", []) if isinstance(data, dict) else []
    normalized = []
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        player = event.get("player") or {}
        sub_in = event.get("sub_in_player") or {}
        normalized.append({
            "type": event.get("event_type"),
            "minute": event.get("minute"),
            "minute_added": event.get("minute_added", 0),
            "period": event.get("period"),
            "team_id": event.get("team_id"),
            "player": player.get("name"),
            "sub_in_player": sub_in.get("name"),
            "score_home": event.get("score_home"),
            "score_away": event.get("score_away"),
            "is_own_goal": event.get("is_own_goal", False),
            "is_penalty": event.get("is_penalty", False),
        })
    goals = [event for event in normalized if event["type"] == "goal"]
    return {
        "events": normalized,
        "goals": goals,
        "goals_after_75": [
            event for event in goals
            if isinstance(event.get("minute"), (int, float))
            and event["minute"] >= 75
        ],
    }


def normalize_live(live_payload: Any) -> dict:
    data = _unwrap(live_payload)
    if not isinstance(data, dict):
        data = {}
    return {
        "status": data.get("status"),
        "live": data.get("live"),
        "clock": data.get("clock"),
        "stale": data.get("stale"),
        "fetched_at": data.get("fetched_at"),
        "age_seconds": data.get("age_seconds"),
        "live_events_count": len(data.get("events") or []),
        "live_stats_count": len(data.get("stats") or []),
    }


def normalize_match_bundle(bundle: dict) -> dict:
    errors = {
        key: value.get("error")
        for key, value in bundle.items()
        if isinstance(value, dict) and value.get("error")
    }
    return {
        "match": normalize_match(bundle.get("match")),
        "advanced": normalize_advanced(bundle.get("advanced")),
        "stats": normalize_stats(bundle.get("stats")),
        "events": normalize_events(bundle.get("events")),
        "live": normalize_live(bundle.get("live")),
        "source_errors": errors,
        "historical_team_rates_available": False,
        "scanner_scores_calculated": False,
        "notice": (
            "This endpoint normalizes one match only. Historical team rates "
            "are not inferred from a single match; xG is excluded."
        ),
    }
