"""Season and recent-form statistics derived from finished match results/events.

Expected input:
- matches: normalized match dictionaries or PitchAPI match records.
- events_by_match: {match_id: list_of_events}. A key must be present even
  when a successfully fetched match has no goals; absent keys mean unavailable.
All rates are percentages in [0, 100]. No xG is read.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any


def _team_id(value: Any) -> str | None:
    """Return a stable string identifier for provider IDs of any scalar type."""
    if isinstance(value, dict):
        value = value.get("id")
    if value is None or value == "":
        return None
    return str(value)


def _score(match: dict, side: str):
    score = match.get("score") if isinstance(match.get("score"), dict) else {}
    value = score.get(side)
    if value is None:
        value = match.get("score_home" if side == "home" else "score_away")
    try:
        import re
        match = re.search(r"\d+", str(value))
        return int(match.group(0)) if match else None
    except (TypeError, ValueError):
        return None


def _date_key(match: dict) -> str:
    value = match.get("date") or match.get("time_utc") or ""
    return str(value)


def _is_finished(match: dict) -> bool:
    """Reject live/scheduled fixtures even if the provider exposes a score.

    Missing status is tolerated for legacy normalized archives and unit-test
    fixtures; an explicit status must identify a terminal match.
    """
    raw = match.get("status") or match.get("state")
    if raw is None or str(raw).strip() == "":
        return True
    status = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
    terminal = {
        "played", "finished", "full_time", "fulltime", "ft", "completed",
        "ended", "after_extra_time", "after_penalties", "penalties",
    }
    return status in terminal or any(
        token in status for token in ("finished", "full_time", "completed")
    )


def _events_for(events_by_match: dict, match_id: Any):
    """Return events only when the provider supplied a valid event list.

    Missing or malformed event payloads are unavailable data, not a valid
    empty list (which would incorrectly create 0% goal rates).
    """
    raw = events_by_match.get(str(match_id))
    if raw is None:
        return None
    if isinstance(raw, dict):
        if "events" not in raw:
            return None
        raw = raw["events"]
    return raw if isinstance(raw, list) else None


def _rate(successes: int, total: int) -> float | None:
    return round(successes * 100 / total, 2) if total else None


def _relative_index(value: float | None, baseline: float | None) -> float | None:
    if value is None or baseline is None or baseline <= 0:
        return None
    return round(min(100.0, max(0.0, value / baseline * 50.0)), 2)


def _goal_events(events: list) -> list:
    """Return only goal events not explicitly cancelled or disallowed by the provider."""
    rejected_statuses = {"disallowed", "cancelled", "canceled", "overturned", "void", "invalid"}
    result = []
    for event in events:
        if not isinstance(event, dict):
            continue
        event_type = str(event.get("type") or event.get("event_type") or "").strip().lower()
        if event_type != "goal":
            continue
        if any(event.get(key) is True for key in ("is_disallowed", "is_cancelled", "cancelled")):
            continue
        if event.get("is_valid") is False:
            continue
        status = str(event.get("status") or "").strip().lower().replace("-", "_").replace(" ", "_")
        if status in rejected_statuses:
            continue
        decision = str(event.get("var_decision") or "").strip().lower()
        if any(token in decision for token in ("disallow", "overturn", "cancel", "void")):
            continue
        result.append(event)
    return result


def reconcile_goal_events(
    events: Any,
    home_score: Any,
    away_score: Any,
    home_team_id: Any = None,
    away_team_id: Any = None,
) -> list[dict] | None:
    """Return only goal events that reconcile with the confirmed final score.

    The PitchAPI feed's score_home/score_away fields represent the running
    score immediately before the goal event. For lists whose raw goal count
    disagrees with the final score, a conservative replay can remove stale
    duplicate event rows: accept an event only when its score equals the
    current running score, then increment the side identified by team_id.
    A gap, unknown team, missing score context or final-score disagreement
    leaves the whole event list unavailable rather than guessing.
    """
    if not isinstance(events, list):
        return None
    try:
        final_home, final_away = int(home_score), int(away_score)
    except (TypeError, ValueError):
        return None
    if final_home < 0 or final_away < 0:
        return None
    goals = _goal_events(events)
    expected_goals = final_home + final_away
    home_id, away_id = _team_id(home_team_id), _team_id(away_team_id)
    if len(goals) == expected_goals:
        # When every event has a credited team, verify the score split too.
        # Matching only the total goal count can silently assign a home goal
        # to the away team and corrupt scored/conceded recurrence rates.
        credited_ids = [_team_id(event.get("team_id")) for event in goals]
        if home_id and away_id and all(team_id in {home_id, away_id} for team_id in credited_ids):
            if credited_ids.count(home_id) != final_home or credited_ids.count(away_id) != final_away:
                return None
        return goals
    if not home_id or not away_id:
        return None

    running_home = running_away = 0
    accepted = []
    for event in goals:
        event_home = _score(event, "home")
        event_away = _score(event, "away")
        team_id = _team_id(event.get("team_id"))
        if event_home is None or event_away is None or team_id not in {home_id, away_id}:
            return None
        if event_home == running_home and event_away == running_away:
            if team_id == home_id:
                running_home += 1
            else:
                running_away += 1
            accepted.append(event)
            continue
        # A score behind the current state is a stale duplicate/correction.
        # A score ahead of it indicates a missing goal or an unsafe sequence.
        if event_home <= running_home and event_away <= running_away:
            continue
        return None

    if running_home == final_home and running_away == final_away and len(accepted) == expected_goals:
        return accepted
    return None


def event_list_matches_score(
    events: Any,
    home_score: Any,
    away_score: Any,
    home_team_id: Any = None,
    away_team_id: Any = None,
) -> bool:
    """Verify a goal-event list, including safe stale-duplicate reconciliation."""
    return reconcile_goal_events(
        events, home_score, away_score, home_team_id, away_team_id
    ) is not None


def _minute(event: dict) -> int | None:
    value = event.get("minute")
    try:
        import re
        match = re.search(r"\d+", str(value))
        return int(match.group(0)) if match else None
    except (TypeError, ValueError):
        return None


def _credited_goal_team_ids(goals: list, home_id: str, away_id: str) -> list[tuple[dict, str | None]]:
    """Use PitchAPI team_id as the credited side, including own goals.

    Cross-checking the current cache showed that, in all 11,589 event lists
    whose goal count matched the final score, counting team_id by side exactly
    reproduced both final scores, including 971 matches containing own goals.
    The score fields are the pre-event running score; treating their deltas as
    post-event attribution misassigned goals in a material number of matches.
    """
    resolved = []
    for event in goals:
        team_id = _team_id(event.get("team_id"))
        credited = team_id if team_id in {home_id, away_id} else None
        resolved.append((event, credited))
    return resolved


def build_team_history(matches: list[dict], events_by_match: dict[str, Any]) -> dict:
    """Aggregate all supplied finished matches into per-team season metrics."""
    teams = defaultdict(lambda: {
        "name": None, "matches": 0, "goals_for": 0, "goals_against": 0,
        "home_matches": 0, "home_scored": 0, "home_conceded": 0,
        "away_matches": 0, "away_scored": 0, "away_conceded": 0,
        "first_half_available": 0, "first_half_scored": 0, "first_half_conceded": 0,
        "home_first_half_available": 0, "home_first_half_scored": 0, "home_first_half_conceded": 0,
        "away_first_half_available": 0, "away_first_half_scored": 0, "away_first_half_conceded": 0,
        "late_available": 0, "late_scored": 0, "late_conceded": 0,
        "home_late_available": 0, "home_late_scored": 0, "home_late_conceded": 0,
        "away_late_available": 0, "away_late_scored": 0, "away_late_conceded": 0,
        "_recent": [],
    })
    total_goals = 0
    total_team_match_records = 0
    first_half_involvement_matches = 0
    first_half_team_match_records = 0
    late_involvement_matches = 0
    late_team_match_records = 0
    valid_event_matches = 0
    invalid_event_matches = 0
    unusable_timing_matches = 0

    finished = []
    for match in matches:
        if not isinstance(match, dict) or not _is_finished(match):
            continue
        home_id = _team_id(match.get("home_team")) or match.get("home_team_id")
        away_id = _team_id(match.get("away_team")) or match.get("away_team_id")
        hs, aws = _score(match, "home"), _score(match, "away")
        if not home_id or not away_id or hs is None or aws is None:
            continue
        match_id = match.get("id")
        if not match_id:
            continue
        finished.append((match, str(home_id), str(away_id), hs, aws))

    # Provider pagination or merged archives can repeat a fixture. Count each
    # stable match ID once so duplicated rows cannot inflate rates or samples.
    unique_finished = {}
    for row in finished:
        unique_finished.setdefault(str(row[0].get("id")), row)
    finished = list(unique_finished.values())
    finished.sort(key=lambda row: _date_key(row[0]))
    for match, home_id, away_id, hs, aws in finished:
        total_goals += hs + aws
        total_team_match_records += 2
        home = teams[home_id]
        away = teams[away_id]
        home["name"] = home["name"] or (match.get("home_team", {}).get("name") if isinstance(match.get("home_team"), dict) else match.get("home_team_name"))
        away["name"] = away["name"] or (match.get("away_team", {}).get("name") if isinstance(match.get("away_team"), dict) else match.get("away_team_name"))
        home["matches"] += 1
        away["matches"] += 1
        home["goals_for"] += hs
        home["goals_against"] += aws
        away["goals_for"] += aws
        away["goals_against"] += hs
        home["home_matches"] += 1
        home["home_scored"] += hs
        home["home_conceded"] += aws
        away["away_matches"] += 1
        away["away_scored"] += aws
        away["away_conceded"] += hs

        raw_events = _events_for(events_by_match, match.get("id"))
        evs = None
        if raw_events is not None:
            evs = reconcile_goal_events(raw_events, hs, aws, home_id, away_id)
            if evs is None:
                invalid_event_matches += 1
            else:
                valid_event_matches += 1
        # A score-reconciled event list is not necessarily usable for timing:
        # without every goal minute, period-specific rates would turn unknowns
        # into false negatives. Keep score verification separate from timing coverage.
        timing_events = evs
        if timing_events is not None:
            timing_goals = _goal_events(timing_events)
            if any(_minute(event) is None for event in timing_goals):
                timing_events = None
                unusable_timing_matches += 1

        first_home = first_away = late_home = late_away = None
        if timing_events is not None:
            goals = _goal_events(timing_events)
            credited_goals = _credited_goal_team_ids(goals, home_id, away_id)
            first_half_goals = [(event, team_id) for event, team_id in credited_goals if _minute(event) <= 45]
            late_goals = [(event, team_id) for event, team_id in credited_goals if _minute(event) >= 75]
            has_first_half_goal = bool(first_half_goals)
            has_late_goal = bool(late_goals)
            first_half_involvement_matches += int(has_first_half_goal)
            late_involvement_matches += int(has_late_goal)
            first_half_team_match_records += 2
            late_team_match_records += 2

            # Team-specific timing rates require attribution for every goal
            # in the match, not only goals inside the period being measured.
            # An unattributed own goal elsewhere can otherwise hide a score
            # mismatch and make the remaining team's rate look authoritative.
            match_attribution_complete = all(team_id is not None for _event, team_id in credited_goals)
            first_half_attribution_complete = match_attribution_complete
            late_attribution_complete = match_attribution_complete
            first_home = (
                any(team_id == home_id for _event, team_id in first_half_goals)
                if first_half_attribution_complete else None
            )
            first_away = (
                any(team_id == away_id for _event, team_id in first_half_goals)
                if first_half_attribution_complete else None
            )
            late_home = (
                any(team_id == home_id for _event, team_id in late_goals)
                if late_attribution_complete else None
            )
            late_away = (
                any(team_id == away_id for _event, team_id in late_goals)
                if late_attribution_complete else None
            )

            if first_half_attribution_complete:
                home["first_half_available"] += 1
                away["first_half_available"] += 1
                home["first_half_scored"] += int(first_home)
                home["first_half_conceded"] += int(first_away)
                away["first_half_scored"] += int(first_away)
                away["first_half_conceded"] += int(first_home)
                home["home_first_half_available"] += 1
                home["home_first_half_scored"] += int(first_home)
                home["home_first_half_conceded"] += int(first_away)
                away["away_first_half_available"] += 1
                away["away_first_half_scored"] += int(first_away)
                away["away_first_half_conceded"] += int(first_home)

            if late_attribution_complete:
                home["late_available"] += 1
                away["late_available"] += 1
                home["late_scored"] += int(late_home)
                home["late_conceded"] += int(late_away)
                away["late_scored"] += int(late_away)
                away["late_conceded"] += int(late_home)
                home["home_late_available"] += 1
                home["home_late_scored"] += int(late_home)
                home["home_late_conceded"] += int(late_away)
                away["away_late_available"] += 1
                away["away_late_scored"] += int(late_away)
                away["away_late_conceded"] += int(late_home)

            involvement_home = bool(first_half_goals)
            involvement_away = bool(first_half_goals)
            late_involvement = bool(late_goals)
        else:
            involvement_home = involvement_away = late_involvement = None

        event_available = timing_events is not None
        home["_recent"].append({
            "date": _date_key(match),
            "venue": "home",
            "event_available": event_available,
            "first_half_scored": first_home,
            "first_half_conceded": first_away,
            "first_half_involvement": involvement_home,
            "late_goal_scored": late_home,
            "late_goal_conceded": late_away,
            "late_goal_involvement": late_involvement,
        })
        away["_recent"].append({
            "date": _date_key(match),
            "venue": "away",
            "event_available": event_available,
            "first_half_scored": first_away,
            "first_half_conceded": first_home,
            "first_half_involvement": involvement_away,
            "late_goal_scored": late_away,
            "late_goal_conceded": late_home,
            "late_goal_involvement": late_involvement,
        })

    league_avg_goals_per_team_match = (
        total_goals / total_team_match_records if total_team_match_records else None
    )
    # Team rates are match-incidence rates (did either side score in the
    # period?), not goal counts. Use the same unit for the league baseline:
    # multiple goals in one match must not inflate the reference rate.
    league_first_half_involvement = (
        first_half_involvement_matches / first_half_team_match_records * 100
        if first_half_team_match_records else None
    )
    league_late_involvement = (
        late_involvement_matches / late_team_match_records * 100
        if late_team_match_records else None
    )

    output = {}
    for team_id, item in teams.items():
        matches_played = item["matches"]
        home_n, away_n = item["home_matches"], item["away_matches"]
        first_n, late_n = item["first_half_available"], item["late_available"]
        recent_all = sorted(item["_recent"], key=lambda x: x["date"], reverse=True)
        recent = recent_all[:5]

        def recent_rate(key):
            # A "last five" signal is valid only when all five most recent
            # played matches have verified event histories. Never turn a
            # partial 1-4 match sample into a misleading five-match form rate.
            valid = [row[key] for row in recent if row[key] is not None]
            if len(recent) < 5 or len(valid) != 5:
                return None
            return _rate(sum(valid), 5)

        recent_event_matches = sum(
            1 for row in recent if row.get("event_available") is True
        )

        avg_scored = item["goals_for"] / matches_played if matches_played else None
        avg_conceded = item["goals_against"] / matches_played if matches_played else None
        attack_index = _relative_index(avg_scored, league_avg_goals_per_team_match)
        defence_vulnerability_index = _relative_index(avg_conceded, league_avg_goals_per_team_match)
        dynamics = (
            round((attack_index + defence_vulnerability_index) / 2, 2)
            if attack_index is not None and defence_vulnerability_index is not None else None
        )

        output[team_id] = {
            "team_id": team_id,
            "team_name": item["name"],
            "matches": matches_played,
            # Keep the latest 20 match-level event outcomes for the independent
            # recurrence module; None means event history was unavailable.
            "recent_matches": recent_all[:20],
            "goals_scored_per_match": round(avg_scored, 3) if avg_scored is not None else None,
            "goals_conceded_per_match": round(avg_conceded, 3) if avg_conceded is not None else None,
            "btts_rate": _rate(sum(1 for m, h, a, hs, aws in finished if team_id in (h, a) and hs > 0 and aws > 0), matches_played),
            "home": {
                "matches": home_n,
                "goals_scored_per_match": round(item["home_scored"] / home_n, 3) if home_n else None,
                "goals_conceded_per_match": round(item["home_conceded"] / home_n, 3) if home_n else None,
                "first_half_scored_rate": _rate(item["home_first_half_scored"], item["home_first_half_available"]),
                "first_half_conceded_rate": _rate(item["home_first_half_conceded"], item["home_first_half_available"]),
                "first_half_sample_matches": item["home_first_half_available"],
                "late_scored_rate": _rate(item["home_late_scored"], item["home_late_available"]),
                "late_conceded_rate": _rate(item["home_late_conceded"], item["home_late_available"]),
                "late_sample_matches": item["home_late_available"],
            },
            "away": {
                "matches": away_n,
                "goals_scored_per_match": round(item["away_scored"] / away_n, 3) if away_n else None,
                "goals_conceded_per_match": round(item["away_conceded"] / away_n, 3) if away_n else None,
                "first_half_scored_rate": _rate(item["away_first_half_scored"], item["away_first_half_available"]),
                "first_half_conceded_rate": _rate(item["away_first_half_conceded"], item["away_first_half_available"]),
                "first_half_sample_matches": item["away_first_half_available"],
                "late_scored_rate": _rate(item["away_late_scored"], item["away_late_available"]),
                "late_conceded_rate": _rate(item["away_late_conceded"], item["away_late_available"]),
                "late_sample_matches": item["away_late_available"],
            },
            "first_half": {
                "scored_rate": _rate(item["first_half_scored"], first_n),
                "conceded_rate": _rate(item["first_half_conceded"], first_n),
                "last5_form": recent_rate("first_half_involvement"),
                "attack_defense": _relative_index(
                    ((item["first_half_scored"] + item["first_half_conceded"]) / (2 * first_n))
                    if first_n else None,
                    (league_first_half_involvement / 100) if league_first_half_involvement else None,
                ),
                "sample_matches": first_n,
                "last5_event_matches": recent_event_matches,
                "last5_window_matches": len(recent),
            },
            "late_goal": {
                "scored_rate": _rate(item["late_scored"], late_n),
                "conceded_rate": _rate(item["late_conceded"], late_n),
                "last5_form": recent_rate("late_goal_involvement"),
                "attack_defense": _relative_index(
                    ((item["late_scored"] + item["late_conceded"]) / (2 * late_n))
                    if late_n else None,
                    (league_late_involvement / 100) if league_late_involvement else None,
                ),
                "sample_matches": late_n,
                "last5_event_matches": recent_event_matches,
                "last5_window_matches": len(recent),
            },
            "overall_attack_defense_index": dynamics,
        }
    return {
        "matches_processed": len(finished),
        "teams_count": len(output),
        "league_average_goals_per_team_match": round(league_avg_goals_per_team_match, 3) if league_avg_goals_per_team_match is not None else None,
        "teams": output,
        "data_quality": {
            "matches_with_event_data": valid_event_matches,
            "matches_with_invalid_event_data": invalid_event_matches,
            "matches_with_unusable_timing_data": unusable_timing_matches,
            "matches_with_timing_data": valid_event_matches - unusable_timing_matches,
            "first_half_and_late_rates_use_only_verified_event_histories_with_complete_goal_minutes": True,
            "xg_used": False,
        },
    }


EVENT_MIN_TEAM_MATCHES = 8
EVENT_MIN_VENUE_MATCHES = 4


def first_half_inputs(home: dict, away: dict) -> tuple[dict, dict] | None:
    h, a = home.get("first_half", {}), away.get("first_half", {})
    home_venue, away_venue = home.get("home", {}), away.get("away", {})
    if (
        int(h.get("sample_matches") or 0) < EVENT_MIN_TEAM_MATCHES
        or int(a.get("sample_matches") or 0) < EVENT_MIN_TEAM_MATCHES
        or int(home_venue.get("first_half_sample_matches") or 0) < EVENT_MIN_VENUE_MATCHES
        or int(away_venue.get("first_half_sample_matches") or 0) < EVENT_MIN_VENUE_MATCHES
    ):
        return None
    if any(v is None for v in (h.get("scored_rate"), h.get("conceded_rate"), h.get("last5_form"), h.get("attack_defense"),
                               home.get("home", {}).get("first_half_scored_rate"), home.get("home", {}).get("first_half_conceded_rate"),
                               a.get("scored_rate"), a.get("conceded_rate"), a.get("last5_form"), a.get("attack_defense"),
                               away.get("away", {}).get("first_half_scored_rate"), away.get("away", {}).get("first_half_conceded_rate"))):
        return None
    return (
        {"first_half_scored": h["scored_rate"], "first_half_conceded": h["conceded_rate"],
         "home_away_scored": home["home"]["first_half_scored_rate"],
         "home_away_conceded": home["home"]["first_half_conceded_rate"],
         "last5_form": h["last5_form"], "attack_defense": h["attack_defense"]},
        {"first_half_scored": a["scored_rate"], "first_half_conceded": a["conceded_rate"],
         "home_away_scored": away["away"]["first_half_scored_rate"],
         "home_away_conceded": away["away"]["first_half_conceded_rate"],
         "last5_form": a["last5_form"], "attack_defense": a["attack_defense"]},
    )


def late_goal_inputs(home: dict, away: dict) -> tuple[dict, dict] | None:
    h, a = home.get("late_goal", {}), away.get("late_goal", {})
    home_venue, away_venue = home.get("home", {}), away.get("away", {})
    if (
        int(h.get("sample_matches") or 0) < EVENT_MIN_TEAM_MATCHES
        or int(a.get("sample_matches") or 0) < EVENT_MIN_TEAM_MATCHES
        or int(home_venue.get("late_sample_matches") or 0) < EVENT_MIN_VENUE_MATCHES
        or int(away_venue.get("late_sample_matches") or 0) < EVENT_MIN_VENUE_MATCHES
    ):
        return None
    if any(v is None for v in (h.get("scored_rate"), h.get("conceded_rate"), h.get("last5_form"), h.get("attack_defense"),
                               home.get("home", {}).get("late_scored_rate"), home.get("home", {}).get("late_conceded_rate"),
                               a.get("scored_rate"), a.get("conceded_rate"), a.get("last5_form"), a.get("attack_defense"),
                               away.get("away", {}).get("late_scored_rate"), away.get("away", {}).get("late_conceded_rate"))):
        return None
    return (
        {"late_scored": h["scored_rate"], "late_conceded": h["conceded_rate"],
         "home_away_scored": home["home"]["late_scored_rate"],
         "home_away_conceded": home["home"]["late_conceded_rate"],
         "last5_form": h["last5_form"], "attack_defense": h["attack_defense"]},
        {"late_scored": a["scored_rate"], "late_conceded": a["conceded_rate"],
         "home_away_scored": away["away"]["late_scored_rate"],
         "home_away_conceded": away["away"]["late_conceded_rate"],
         "last5_form": a["last5_form"], "attack_defense": a["attack_defense"]},
    )



BTTS_MIN_TEAM_MATCHES = 8
BTTS_MIN_VENUE_MATCHES = 5


def btts_sample_size_ok(home: dict, away: dict) -> bool:
    """Check minimum season and venue sample sizes for a BTTS estimate."""
    home_venue = home.get("home", {})
    away_venue = away.get("away", {})
    return (
        int(home.get("matches") or 0) >= BTTS_MIN_TEAM_MATCHES
        and int(away.get("matches") or 0) >= BTTS_MIN_TEAM_MATCHES
        and int(home_venue.get("matches") or 0) >= BTTS_MIN_VENUE_MATCHES
        and int(away_venue.get("matches") or 0) >= BTTS_MIN_VENUE_MATCHES
    )


def btts_inputs(home: dict, away: dict, league_average: float | None) -> dict | None:
    """Return Poisson-model inputs only when season and venue samples are adequate."""
    if league_average is None or league_average <= 0 or not btts_sample_size_ok(home, away):
        return None
    home_venue = home.get("home", {})
    away_venue = away.get("away", {})
    values = (
        home_venue.get("goals_scored_per_match"),
        home_venue.get("goals_conceded_per_match"),
        away_venue.get("goals_scored_per_match"),
        away_venue.get("goals_conceded_per_match"),
    )
    if any(value is None for value in values):
        return None
    return {
        "attack_home": values[0],
        "defence_home": values[1],
        "attack_away": values[2],
        "defence_away": values[3],
        "league_average": league_average,
    }
