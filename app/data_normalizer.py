"""Normalize PitchAPI payloads without using xG fields."""
from __future__ import annotations

import re
from typing import Any


def _unwrap(payload: Any) -> Any:
    current = payload
    for _ in range(5):
        if isinstance(current, dict) and isinstance(current.get("data"), (dict, list)):
            current = current["data"]
        else:
            break
    return current


def _number(raw: Any) -> tuple[float | None, float | None]:
    if raw is None:
        return None, None
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(raw).strip())
    if not match:
        return None, None
    value = float(match.group(0).replace(",", "."))
    pct = re.search(r"\((-?\d+(?:[.,]\d+)?)\s*%\)", str(raw))
    return value, float(pct.group(1).replace(",", ".")) if pct else None


def _team_summary(team: Any, fallback_id: Any = None, fallback_name: Any = None) -> dict:
    if not isinstance(team, dict):
        team = {}
    return {
        "id": team.get("id") or fallback_id,
        "name": team.get("name") or fallback_name,
    }


def normalize_match(match_payload: Any) -> dict:
    data = _unwrap(match_payload)
    if not isinstance(data, dict):
        data = {}
    league, home, away = data.get("league") or {}, data.get("home_team") or {}, data.get("away_team") or {}
    return {
        "id": data.get("id"),
        "date": data.get("date"),
        "time_utc": data.get("time_utc"),
        "status": data.get("status"),
        "league": {"id": league.get("id"), "name": league.get("name")},
        "season": data.get("season"),
        "home_team": _team_summary(home),
        "away_team": _team_summary(away),
        "score": {"home": data.get("score_home"), "away": data.get("score_away")},
        "round": data.get("round_name"),
    }


def normalize_advanced(advanced_payload: Any) -> dict:
    data = _unwrap(advanced_payload)
    teams = data.get("teams", []) if isinstance(data, dict) else []
    allowed = {
        "actions", "passes", "pass_accuracy", "progressive_passes",
        "passes_into_box", "key_passes", "carries", "progressive_carries",
        "carries_into_final_third", "carries_into_box", "take_ons",
        "take_ons_won", "chances_created", "tackles", "interceptions",
        "blocks", "clearances", "duels_won", "aerials", "aerials_won",
        "ppda", "defensive_actions", "high_turnovers",
        "counterpress_regains_5s", "ball_recovery_time", "possession_pct",
        "field_tilt", "final_third_entries", "box_entries",
        "passes_per_sequence", "sequence_time", "direct_speed",
        "buildup_attacks", "direct_attacks",
    }
    output = []
    for entry in teams if isinstance(teams, list) else []:
        if not isinstance(entry, dict):
            continue
        team = entry.get("team")
        metrics = {}
        for section in ("passing", "carrying", "creation", "defending", "territory", "tempo"):
            values = entry.get(section) or {}
            if isinstance(values, dict):
                for key, value in values.items():
                    if key in allowed:
                        metrics[key] = value
        if "actions" in entry:
            metrics["actions"] = entry["actions"]
        output.append({
            "team": _team_summary(
                team,
                entry.get("team_id") or entry.get("id"),
                entry.get("team_name") or entry.get("name"),
            ),
            "side": entry.get("side"),
            "metrics": metrics,
        })
    return {"teams": output}


def _period_entries(periods: Any):
    if isinstance(periods, dict):
        for name, value in periods.items():
            if isinstance(value, dict):
                yield {"period": name, **value}
    elif isinstance(periods, list):
        yield from (p for p in periods if isinstance(p, dict))


def normalize_stats(stats_payload: Any) -> dict:
    data = _unwrap(stats_payload)
    periods = data.get("periods", []) if isinstance(data, dict) else []
    normalized = {}
    for period in _period_entries(periods):
        name = period.get("period") or period.get("name") or "unknown"
        groups_out = {}
        groups = period.get("groups", [])
        if isinstance(groups, dict):
            groups = [{"group_name": key, "items": value} for key, value in groups.items()]
        for group in groups if isinstance(groups, list) else []:
            if not isinstance(group, dict):
                continue
            items_out = {}
            items = group.get("items", [])
            if isinstance(items, dict):
                items = [{"key": key, **(value if isinstance(value, dict) else {"home": None, "away": None})} for key, value in items.items()]
            for item in items if isinstance(items, list) else []:
                if not isinstance(item, dict):
                    continue
                key = item.get("key") or item.get("title") or "unknown"
                searchable = f"{key} {item.get('title') or ''}".lower()
                if "xg" in searchable or "expected goal" in searchable or "expected goals" in searchable:
                    continue
                home_raw, away_raw = item.get("home"), item.get("away")
                home_value, home_pct = _number(home_raw)
                away_value, away_pct = _number(away_raw)
                items_out[str(key)] = {
                    "title": item.get("title"),
                    "home_raw": home_raw, "away_raw": away_raw,
                    "home_value": home_value, "away_value": away_value,
                    "home_percentage": home_pct, "away_percentage": away_pct,
                }
            groups_out[group.get("group_name") or group.get("name") or "Other"] = items_out
        normalized[str(name)] = groups_out
    return {
        "home_team": _team_summary(data.get("home_team")) if isinstance(data, dict) else {},
        "away_team": _team_summary(data.get("away_team")) if isinstance(data, dict) else {},
        "periods": normalized,
        "xg_used": False,
    }


def normalize_events(events_payload: Any) -> dict:
    data = _unwrap(events_payload)
    events = data.get("events", []) if isinstance(data, dict) else []
    normalized = []
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        player, sub_in = event.get("player") or {}, event.get("sub_in_player") or {}
        normalized.append({
            "type": event.get("event_type"),
            "minute": event.get("minute"),
            "minute_added": event.get("minute_added", 0),
            "period": event.get("period"),
            "team_id": event.get("team_id"),
            "player": player.get("name") if isinstance(player, dict) else player,
            "sub_in_player": sub_in.get("name") if isinstance(sub_in, dict) else sub_in,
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
            if isinstance(event.get("minute"), (int, float)) and event["minute"] >= 75
        ],
    }


def normalize_live(live_payload: Any) -> dict:
    data = _unwrap(live_payload)
    if not isinstance(data, dict):
        data = {}
    return {
        "status": data.get("status"), "live": data.get("live"),
        "clock": data.get("clock"), "stale": data.get("stale"),
        "fetched_at": data.get("fetched_at"), "age_seconds": data.get("age_seconds"),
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
        "notice": "One match is not enough to derive season rates. xG is excluded.",
    }
