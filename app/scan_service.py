"""Run active scanners using the prebuilt historical cache."""
from __future__ import annotations

import json
import httpx
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .engine import btts_probability
from .first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from .late_goal_engine import TeamStats, calculate_late_goal_score
from .late_goal_timing_engine import TeamStats as TimingTeamStats, calculate_late_goal_timing_score
from .historical_stats import btts_inputs, btts_sample_size_ok, first_half_inputs, late_goal_inputs
from .pitchapi import extract_matches, get_pitchapi_date, get_pitchapi_match_live
from .recurrence_engine import _is_league_competition
from .directional_recurrence import build_directional_watchlist
from .model_versions import MODEL_VERSIONS
from .prospective_audit import timestamp


CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "history.json"
THRESHOLD = 75.0
# Temporary research focus, 20 Dec 2026. Preserve engines, event cache and
# historical settlements; do not make new timing selections/evaluations.
ACTIVE_SCANNERS = frozenset({"BTTS"})
PAUSED_SCANNERS = frozenset({"First Half Goal", "Late Goal", "Late Goal Timing"})
SCAN_NOTE = (
    "Prévisions calculées sur les 7 dates UTC à partir d'aujourd'hui. "
    "BTTS est une estimation en pourcentage. First Half Goal est une note sur 100 "
    "calculée avant match uniquement lorsque l'historique saisonnier des événements "
    "est complet. Late Goal est une note sur 100 strictement en direct à partir de "
    "la 75e minute; ce moteur historique n'est jamais évalué avant match. "
    "Les nouvelles concordances directionnelles (1ère MT et 75+) sont pré-match, distinctes des sélections officielles. Late Goal Timing est un "
    "modèle expérimental en direct qui exige le temps additionnel officiel après "
    "90 minutes. Les scans sont espacés de 30 minutes: les fenêtres live courtes "
    "peuvent donc être manquées et le scanner ne constitue pas une surveillance "
    "continue. Les sélections et les résultats sous le seuil sont séparés. "
    "Si la date du coup d'envoi manque chez PitchAPI, date reste null et "
    "scan_date_utc indique uniquement la date du scan."
)
LATEST_SCAN: dict | None = None
LATEST_SCAN_FETCHED_AT = 0.0
LATEST_SCAN_CACHE_TTL_SECONDS = 30


async def get_latest_scan():
    global LATEST_SCAN, LATEST_SCAN_FETCHED_AT
    now_monotonic = time.monotonic()
    if LATEST_SCAN is not None and now_monotonic - LATEST_SCAN_FETCHED_AT < LATEST_SCAN_CACHE_TTL_SECONDS:
        return LATEST_SCAN
    # Durable public result is stored on a separate Git branch by GitHub Actions.
    url = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/latest_scan.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            if response.status_code == 200:
                LATEST_SCAN = response.json()
                LATEST_SCAN_FETCHED_AT = time.monotonic()
                return LATEST_SCAN
    except (httpx.HTTPError, ValueError):
        pass
    return LATEST_SCAN


def _identifier(value: Any):
    return value.get("id") if isinstance(value, dict) else value


def _live_clock(live_payload: Any, match: dict) -> tuple[int | None, int | None, int | None]:
    """Return (regular-time minute, elapsed stoppage minute, official added-time total)."""
    containers = []
    data = live_payload
    for _ in range(5):
        if isinstance(data, dict):
            containers.append(data)
            nested = data.get("data")
            if isinstance(nested, dict):
                data = nested
                continue
        break
    if isinstance(match, dict):
        containers.append(match)

    def as_int(value):
        if isinstance(value, bool) or value is None:
            return None
        found = re.search(r"\d+", str(value))
        return int(found.group(0)) if found else None

    def parse_minute(value):
        if isinstance(value, bool) or value is None:
            return None, None
        found = re.search(r"(\d{1,3})(?:\s*\+\s*(\d{1,2}))?", str(value).strip())
        if not found:
            return None, None
        return int(found.group(1)), int(found.group(2)) if found.group(2) is not None else None

    minute = elapsed_added = added_total = None
    for container in containers:
        clock = container.get("clock")
        if isinstance(clock, dict):
            if minute is None:
                minute, parsed_added = parse_minute(clock.get("minute", clock.get("elapsed_minute", clock.get("current_minute"))))
                if elapsed_added is None and parsed_added is not None:
                    elapsed_added = parsed_added
            if elapsed_added is None:
                elapsed_added = as_int(clock.get("added_minute", clock.get("stoppage_minute", clock.get("minute_added"))))
            if added_total is None:
                for key in ("added_time_total", "added_time", "stoppage_time_total", "stoppage_time_minutes", "injury_time"):
                    added_total = as_int(clock.get(key))
                    if added_total is not None:
                        break
        elif clock is not None and minute is None:
            found = re.search(r"(\d{1,3})(?:\s*\+\s*(\d{1,2}))?", str(clock).strip())
            if found:
                minute = int(found.group(1))
                if found.group(2) is not None:
                    elapsed_added = int(found.group(2))

        if minute is None:
            for key in ("minute", "elapsed_minute", "current_minute"):
                minute, parsed_added = parse_minute(container.get(key))
                if minute is not None:
                    if elapsed_added is None and parsed_added is not None:
                        elapsed_added = parsed_added
                    break
        if elapsed_added is None:
            for key in ("added_minute", "stoppage_minute", "minute_added"):
                elapsed_added = as_int(container.get(key))
                if elapsed_added is not None:
                    break
        if added_total is None:
            for key in ("added_time_total", "added_time", "stoppage_time_total", "stoppage_time_minutes", "injury_time"):
                added_total = as_int(container.get(key))
                if added_total is not None:
                    break

    if minute is not None and minute > 90 and elapsed_added is None:
        elapsed_added = minute - 90
        minute = 90
    return minute, elapsed_added, added_total


def _live_minute(live_payload: Any, match: dict) -> int | None:
    """Keep the base minute for legacy scanners; preserve added time separately."""
    minute, _elapsed_added, _added_total = _live_clock(live_payload, match)
    return minute


def _status(match: dict) -> str:
    return str(match.get("status") or "").lower().replace("-", "_").replace(" ", "_")


def _kickoff_fields(match: dict) -> dict:
    """Expose the kickoff date/time using PitchAPI's documented UTC fields."""
    raw_date = match.get("date")
    time_utc = match.get("time_utc")
    date_value = str(raw_date).strip() if raw_date else None
    if not date_value and isinstance(time_utc, str) and len(time_utc) >= 10:
        date_value = time_utc[:10]
    return {
        "date": date_value,
        "kickoff_time_utc": time_utc,
        "kickoff_datetime_utc": time_utc,
        "date_missing_from_provider": date_value is None,
        "date_source": "date" if raw_date else ("time_utc" if date_value else None),
    }


def _is_prematch_candidate(status: str, kickoff: dict, observed_at: datetime) -> bool:
    """Provider status alone is not sufficient if the kickoff has arrived."""
    start = timestamp(kickoff.get("kickoff_datetime_utc"))
    return _is_upcoming(status) and start is not None and observed_at < start


def _observed_live_score(payload: Any, match: dict, minute: int, elapsed: int | None):
    """Use only a score from a source with the same clock, not a mixed snapshot."""
    source = payload if isinstance(payload, dict) else match
    for _ in range(5):
        if not isinstance(source, dict):
            return None
        clock_minute, clock_added, _ = _live_clock(source, {})
        if clock_minute == minute and (clock_added or 0) == (elapsed or 0):
            candidates = [(source.get("score_home"), source.get("score_away"))]
            score = source.get("score")
            if isinstance(score, dict):
                candidates.append((score.get("home"), score.get("away")))
            for home, away in candidates:
                if all(isinstance(v,int) and not isinstance(v,bool) and v >= 0 for v in (home,away)):
                    return {"home": home, "away": away}
        source = source.get("data")
    return None


def _data_quality(home: dict, away: dict, history: dict, cache_generated_at: Any) -> dict:
    """Expose data coverage separately from prediction scores."""
    home_n = int(home.get("matches") or 0)
    away_n = int(away.get("matches") or 0)
    home_venue_n = int((home.get("home") or {}).get("matches") or 0)
    away_venue_n = int((away.get("away") or {}).get("matches") or 0)
    sample = min(100.0, min(home_n, away_n) / 10 * 100)
    venue = min(100.0, min(home_venue_n, away_venue_n) / 5 * 100)
    try:
        events = max(0.0, min(100.0, float(history.get("event_coverage_percent") or 0)))
    except (TypeError, ValueError):
        events = 0.0
    age = None
    freshness = 0.0
    try:
        stamp = datetime.fromisoformat(str(cache_generated_at).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        age = max(0.0, (datetime.now(timezone.utc) - stamp).total_seconds() / 86400)
        freshness = 100.0 if age <= 3 else 70.0 if age <= 7 else 30.0 if age <= 14 else 0.0
    except (TypeError, ValueError):
        pass
    events_complete = history.get("events_complete") is True and events >= 100.0
    # Keep the displayed score conservative: rounding 99.75 to 100 would
    # contradict an incomplete event-history flag. Truncation also prevents
    # any partially missing component from being rounded up to a perfect score.
    score = int(sample * .40 + venue * .25 + events * .25 + freshness * .10)
    flags = []
    if min(home_n, away_n) < 10:
        flags.append("Échantillon saison inférieur à 10 matchs.")
    if min(home_venue_n, away_venue_n) < 5:
        flags.append("Moins de 5 matchs domicile/extérieur.")
    if not events_complete:
        flags.append("Historique des événements incomplet.")
    if age is None or age > 7:
        flags.append("Cache historique absent, invalide ou âgé de plus de 7 jours.")
    return {"score": score, "level": "high" if score >= 80 else "medium" if score >= 60 else "low",
            "components": {"season_sample": round(sample), "venue_sample": round(venue),
                           "event_coverage": round(events), "history_freshness": round(freshness)},
            "history_age_days": round(age, 1) if age is not None else None,
            "flags": flags, "used_to_change_prediction_score": False}


def _form_conflicts(stats: dict) -> list[str]:
    season, recent = stats.get("scored_rate"), stats.get("last5_form")
    if season is None or recent is None:
        return []
    if season >= 65 and recent <= 35:
        return ["Signal saison favorable mais forme récente faible."]
    if season <= 35 and recent >= 65:
        return ["Forme récente favorable mais historique de saison faible."]
    return []


def _is_live(status: str) -> bool:
    return status == "started" or any(
        token in status
        for token in ("live", "in_progress", "inplay", "playing", "first_half", "second_half", "half_time")
    )


def _is_upcoming(status: str) -> bool:
    return status in {"not_started", "scheduled", "upcoming", "fixture"}


def _is_late_goal_candidate(status: str, minute: int | None) -> bool:
    """Late Goal is eligible only in a live match at minute 75 or later."""
    return _is_live(status) and minute is not None and minute >= 75


def history_status() -> dict:
    cache = load_history_cache()
    if not cache.get("available"):
        return {"available": False, "leagues_count": 0, "message": "History cache not built yet."}
    leagues = cache.get("leagues", {})
    return {
        "available": True,
        "generated_at": cache.get("generated_at"),
        "leagues_count": len(leagues),
        "leagues_with_complete_event_history": sum(
            1 for value in leagues.values() if value.get("events_complete") is True
        ),
        "event_coverage": [
            {
                "league": value.get("league_name"),
                "season": value.get("season"),
                "coverage_percent": value.get("event_coverage_percent", 0),
                "events_complete": value.get("events_complete", False),
                "matches_expected": value.get("event_matches_expected", 0),
                "matches_cached": value.get("event_matches_cached", 0),
                "matches_verified": value.get("event_matches_verified", value.get("event_matches_cached", 0)),
                "matches_invalid": value.get("event_matches_invalid", 0),
            }
            for value in leagues.values()
        ],
    }


def load_history_cache(path: Path = CACHE_PATH) -> dict:
    if not path.exists():
        return {"leagues": {}, "available": False}
    with path.open("r", encoding="utf-8") as file:
        payload = json.load(file)
    payload["available"] = True
    return payload


async def run_global_scan() -> dict:
    global LATEST_SCAN, LATEST_SCAN_FETCHED_AT
    cache = load_history_cache()
    if not cache.get("available"):
        LATEST_SCAN = {
            "status": "history_missing",
            "message": "Le cache historique data/history.json n'existe pas encore. Lance le workflow de synchronisation historique.",
            "selections": [],
        }
        return LATEST_SCAN

    now = datetime.now(timezone.utc)
    date = now.date().isoformat()
    dates_to_scan = [
        (now.date() + timedelta(days=offset)).isoformat()
        for offset in range(7)
    ]
    matches_by_id = {}
    fixture_received_at = {}
    provider_matches_count = 0
    errors = []
    for fixture_date in dates_to_scan:
        try:
            payload = await get_pitchapi_date(fixture_date, status="all")
            day_matches = extract_matches(payload)
            received = datetime.now(timezone.utc).isoformat()
            provider_matches_count += len(day_matches)
            for match in day_matches:
                match_id = match.get("id")
                if match_id is not None:
                    matches_by_id.setdefault(str(match_id), match)
                    fixture_received_at.setdefault(str(match_id), received)
        except Exception as exc:
            errors.append({
                "date": fixture_date,
                "scanner": "Fixtures",
                "error": str(exc),
            })
    matches = list(matches_by_id.values())
    leagues_cache = cache.get("leagues", {})
    results = []

    live_matches = [match for match in matches if _is_live(_status(match))]
    live_snapshot_ids = set()
    if live_matches and ACTIVE_SCANNERS & {"Late Goal", "Late Goal Timing"}:
        # Rotate the 55 snapshot slots between runs; Free allows 60/minute.
        slot = int(now.timestamp() // 1800)
        start = (slot * 55) % len(live_matches)
        for offset in range(min(55, len(live_matches))):
            selected_match = live_matches[(start + offset) % len(live_matches)]
            if selected_match.get("id") is not None:
                live_snapshot_ids.add(str(selected_match["id"]))

    live_calls = 0
    live_matches_with_minute = 0
    live_matches_75_plus = 0
    prematch_blocked_kickoff = 0
    btts_blocked_insufficient_sample = 0
    btts_blocked_missing_stats = 0
    first_half_blocked_incomplete_history = 0
    first_half_blocked_missing_stats = 0
    first_half_evaluated_count = 0
    late_goal_blocked_incomplete_history = 0
    late_goal_blocked_missing_stats = 0
    late_goal_evaluated_count = 0
    timing_blocked_incomplete_history = 0
    timing_blocked_missing_stats = 0
    timing_blocked_unknown_added_time = 0
    timing_evaluated_count = 0
    for match in matches:
        league = match.get("league") or {}
        league_id = _identifier(league)
        history = leagues_cache.get(str(league_id)) if league_id else None
        if not history:
            continue
        # The three prediction scanners must use domestic league history only.
        # The same conservative classifier also powers recurrence analytics;
        # ambiguous competitions are excluded rather than mixed into league rates.
        if not _is_league_competition(history):
            continue
        teams = history.get("teams", {})
        home_id = _identifier(match.get("home_team")) or match.get("home_team_id")
        away_id = _identifier(match.get("away_team")) or match.get("away_team_id")
        home_history = teams.get(str(home_id))
        away_history = teams.get(str(away_id))
        if not home_history or not away_history:
            continue

        status = _status(match)
        kickoff = _kickoff_fields(match)
        btts = btts_inputs(
            home_history,
            away_history,
            history.get("league_average_goals_per_team_match"),
        )
        item = {
            "match_id": match.get("id"),
            **kickoff,
            # Stable identity of the historical inputs already used by the
            # scanner. Metadata for independent research; never used to
            # change scores, decisions, or eligibility.
            "research_identity": {
                "league_id": str(league_id),
                "season": history.get("season"),
                "home_team_id": str(home_id),
                "away_team_id": str(away_id),
            },
            "league": league.get("name") if isinstance(league, dict) else None,
            "home_team": (match.get("home_team") or {}).get("name") if isinstance(match.get("home_team"), dict) else match.get("home_team_name"),
            "away_team": (match.get("away_team") or {}).get("name") if isinstance(match.get("away_team"), dict) else match.get("away_team_name"),
            "status": status,
            "history_sample": {
                "home_team_matches": home_history.get("matches"),
                "away_team_matches": away_history.get("matches"),
                "home_venue_matches": home_history.get("home", {}).get("matches"),
                "away_venue_matches": away_history.get("away", {}).get("matches"),
                "event_history_complete": history.get("events_complete") is True,
                "event_coverage_percent": history.get("event_coverage_percent"),
                "first_half_event_samples": {
                    "home_team": (home_history.get("first_half") or {}).get("sample_matches"),
                    "away_team": (away_history.get("first_half") or {}).get("sample_matches"),
                    "home_venue": (home_history.get("home") or {}).get("first_half_sample_matches"),
                    "away_venue": (away_history.get("away") or {}).get("first_half_sample_matches"),
                },
            },
            "data_quality": _data_quality(home_history, away_history, history, cache.get("generated_at")),
            "scanners": {},
            "scanner_inputs": {},
        }

        observed_at = datetime.now(timezone.utc)
        prematch_candidate = _is_prematch_candidate(status, kickoff, observed_at)
        if _is_upcoming(status) and not prematch_candidate:
            prematch_blocked_kickoff += 1
        if prematch_candidate:
            if not btts:
                if not btts_sample_size_ok(home_history, away_history):
                    btts_blocked_insufficient_sample += 1
                else:
                    btts_blocked_missing_stats += 1
            else:
                probability = btts_probability(**btts)
                # Publish the exact historical inputs used by the Poisson estimate
                # so the dashboard can explain the score without changing the model.
                item["model_inputs"] = {
                    "home_scored_per_match": btts["attack_home"],
                    "home_conceded_per_match": btts["defence_home"],
                    "away_scored_per_match": btts["attack_away"],
                    "away_conceded_per_match": btts["defence_away"],
                    "league_average_goals_per_team_match": btts["league_average"],
                }
                item["scanner_inputs"]["BTTS"] = {
                    "attack_home": btts["attack_home"],
                    "defence_home": btts["defence_home"],
                    "attack_away": btts["attack_away"],
                    "defence_away": btts["defence_away"],
                    "league_average": btts["league_average"],
                }
                item["scanners"]["BTTS"] = {
                    "model_version": MODEL_VERSIONS["BTTS"],
                    "observed_at": observed_at.isoformat(),
                    "score": probability,
                    "unit": "percent",
                    "selected": probability >= THRESHOLD,
                    "threshold": THRESHOLD,
                    "method": "Poisson simplified from home/away goals scored and conceded; xG excluded.",
                }

        live_payload = None
        live_observed_at = fixture_received_at.get(str(match.get('id')))
        minute, stoppage_elapsed, stoppage_total = _live_clock(None, match)
        needs_stoppage_clock = minute is not None and minute >= 90 and stoppage_total is None
        if ACTIVE_SCANNERS & {"Late Goal", "Late Goal Timing"} and _is_live(status) and (minute is None or needs_stoppage_clock) and live_calls < 55 and str(match.get("id")) in live_snapshot_ids:
            try:
                live_payload = await get_pitchapi_match_live(str(match.get("id")))
                live_observed_at = datetime.now(timezone.utc).isoformat()
                live_calls += 1
                live_minute, live_elapsed, live_total = _live_clock(live_payload, match)
                minute = live_minute if live_minute is not None else minute
                stoppage_elapsed = live_elapsed if live_elapsed is not None else stoppage_elapsed
                stoppage_total = live_total if live_total is not None else stoppage_total
            except Exception as exc:
                errors.append({"match_id": match.get("id"), "scanner": "Live snapshot", "error": str(exc)})

        if _is_live(status) and minute is not None:
            live_matches_with_minute += 1
            if minute >= 75:
                live_matches_75_plus += 1

        # The target is a goal in the entire first half, not a future live goal.
        # Scoring after kickoff could count a goal already scored.
        first_half_candidate = "First Half Goal" in ACTIVE_SCANNERS and _is_prematch_candidate(status, kickoff, datetime.now(timezone.utc))
        if first_half_candidate:
            if history.get("events_complete") is not True:
                first_half_blocked_incomplete_history += 1
            else:
                first_inputs = first_half_inputs(home_history, away_history)
                if not first_inputs:
                    first_half_blocked_missing_stats += 1
                else:
                    first_half_evaluated_count += 1
                    first_result = calculate_first_half_score(
                        FirstHalfTeamStats(**first_inputs[0]),
                        FirstHalfTeamStats(**first_inputs[1]),
                    )
                    item["scanner_inputs"]["First Half Goal"] = {
                        "home": first_inputs[0],
                        "away": first_inputs[1],
                    }
                    item["scanners"]["First Half Goal"] = {
                        "model_version": MODEL_VERSIONS["First Half Goal"],
                        "observed_at": datetime.now(timezone.utc).isoformat(),
                        "score": first_result["score"],
                        "unit": "points_out_of_100",
                        "selected": first_result["selected"],
                        "threshold": THRESHOLD,
                        "breakdown": first_result,
                        "signal_conflicts": _form_conflicts(home_history.get("first_half", {})) + _form_conflicts(away_history.get("first_half", {})),
                    }

        # Preserve evidence at the time of the live observation. Unknown score
        # and unknown 90+ elapsed time remain unknown rather than being inferred.
        observed_score = _observed_live_score(live_payload, match, minute, stoppage_elapsed) if _is_live(status) and minute is not None else None
        observed_added = 0 if minute is not None and minute < 90 else stoppage_elapsed

        # Late Goal is a live-only strategy. Upcoming fixtures are never
        # scored here; historical pre-match estimates belong to a different
        # strategy and must not be mixed with live 75+ opportunities.
        late_goal_is_live_candidate = "Late Goal" in ACTIVE_SCANNERS and _is_late_goal_candidate(status, minute)
        if late_goal_is_live_candidate:
            if history.get("events_complete") is not True:
                late_goal_blocked_incomplete_history += 1
            else:
                late_inputs = late_goal_inputs(home_history, away_history)
                if not late_inputs:
                    late_goal_blocked_missing_stats += 1
                else:
                    late_result = calculate_late_goal_score(
                        TeamStats(**late_inputs[0]),
                        TeamStats(**late_inputs[1]),
                    )
                    late_goal_evaluated_count += 1
                    item["scanner_inputs"]["Late Goal"] = {
                        "home": late_inputs[0],
                        "away": late_inputs[1],
                    }
                    item["scanners"]["Late Goal"] = {
                        "model_version": MODEL_VERSIONS["Late Goal"],
                        "observed_at": live_observed_at,
                        "observed_score": observed_score,
                        "stoppage_time_elapsed": observed_added,
                        "minute": minute,
                        "prediction_type": "live_75_plus",
                        "score": late_result["score"],
                        "unit": "points_out_of_100",
                        "selected": late_result["selected"],
                        "threshold": THRESHOLD,
                        "method": "Live-only from minute 75; season event history, venue split and last five matches; no xG.",
                        "breakdown": late_result,
                        "signal_conflicts": _form_conflicts(home_history.get("late_goal", {})) + _form_conflicts(away_history.get("late_goal", {})),
                    }


        # Fourth strategy: experimental live timing, independent from Late Goal.
        timing_candidate = "Late Goal Timing" in ACTIVE_SCANNERS and _is_live(status) and minute is not None and minute >= 75
        if timing_candidate:
            if history.get("events_complete") is not True:
                timing_blocked_incomplete_history += 1
            else:
                timing_inputs = late_goal_inputs(home_history, away_history)
                if not timing_inputs:
                    timing_blocked_missing_stats += 1
                elif minute >= 90 and stoppage_total is None:
                    timing_blocked_unknown_added_time += 1
                else:
                    timing_result = calculate_late_goal_timing_score(
                        TimingTeamStats(**{
                            key: timing_inputs[0][key]
                            for key in ("late_scored", "late_conceded", "home_away_scored", "home_away_conceded", "last5_form")
                        }),
                        TimingTeamStats(**{
                            key: timing_inputs[1][key]
                            for key in ("late_scored", "late_conceded", "home_away_scored", "home_away_conceded", "last5_form")
                        }),
                        minute=minute,
                        stoppage_time_elapsed=stoppage_elapsed,
                        stoppage_time_total=stoppage_total,
                    )
                    if timing_result["eligible"]:
                        timing_evaluated_count += 1
                        item["scanner_inputs"]["Late Goal Timing"] = {
                            "home": timing_inputs[0],
                            "away": timing_inputs[1],
                            "minute": minute,
                            "stoppage_time_elapsed": stoppage_elapsed,
                            "stoppage_time_total": stoppage_total,
                        }
                        item["scanners"]["Late Goal Timing"] = {
                            "model_version": MODEL_VERSIONS["Late Goal Timing"],
                            "observed_at": live_observed_at,
                            "observed_score": observed_score,
                            "minute": minute,
                            "prediction_type": "live_timing",
                            "score": timing_result["score"],
                            "unit": "points_out_of_100",
                            "selected": timing_result["selected"],
                            "threshold": THRESHOLD,
                            "experimental": True,
                            "method": "Live-only experimental timing model: season late-goal recurrence, conceded rates, venue split, last-five form and match-clock window. No xG and no live odds feed.",
                            "stoppage_time_elapsed": observed_added,
                            "stoppage_time_total": stoppage_total,
                            "stoppage_time_remaining": timing_result["stoppage_time_remaining"],
                            "odds_included": False,
                            "breakdown": timing_result,
                        }
                    elif timing_result["reason"] == "official_added_time_unavailable":
                        timing_blocked_unknown_added_time += 1

        if item["scanners"]:
            results.append(item)

    # A fixture might kick off while other matches are being processed.
    # Publish only pre-match decisions that are still pre-match at scan completion.
    completed_at = datetime.now(timezone.utc)
    expired_prematch = 0
    for item in results:
        if not _is_prematch_candidate(item["status"], item, completed_at):
            for market in ("BTTS", "First Half Goal"):
                if item["scanners"].pop(market, None) is not None:
                    expired_prematch += 1
                item["scanner_inputs"].pop(market, None)
    results = [item for item in results if item["scanners"]]
    selections = [
        {
            **item,
            "scanners": {
                name: result for name, result in item["scanners"].items()
                if result.get("selected")
            },
        }
        for item in results
        if any(result.get("selected") for result in item["scanners"].values())
    ]
    below_threshold = [
        item for item in results
        if not any(result.get("selected") for result in item["scanners"].values())
    ]

    scanner_summary = {}
    for scanner_name in ("BTTS", "First Half Goal", "Late Goal", "Late Goal Timing"):
        evaluated = [
            item["scanners"][scanner_name]
            for item in results
            if scanner_name in item["scanners"]
        ]
        scanner_summary[scanner_name] = {
            "state": "active" if scanner_name in ACTIVE_SCANNERS else "paused",
            "evaluated": len(evaluated),
            "selected": sum(1 for result in evaluated if result.get("selected")),
            "below_threshold": sum(1 for result in evaluated if not result.get("selected")),
            "threshold": THRESHOLD,
            "unit": "percent" if scanner_name == "BTTS" else "points_out_of_100",
        }

    scanner_summary["BTTS"]["data_diagnostics"] = {
        "blocked_insufficient_sample": btts_blocked_insufficient_sample,
        "blocked_missing_historical_stats": btts_blocked_missing_stats,
        "minimum_team_matches": 8,
        "minimum_home_or_away_venue_matches": 5,
    }
    scanner_summary["First Half Goal"]["data_diagnostics"] = {
        "eligible_matches": first_half_evaluated_count + first_half_blocked_incomplete_history + first_half_blocked_missing_stats,
        "evaluated": scanner_summary["First Half Goal"]["evaluated"],
        "blocked_incomplete_event_history": first_half_blocked_incomplete_history,
        "blocked_missing_historical_rates": first_half_blocked_missing_stats,
    }
    scanner_summary["Late Goal"]["live_diagnostics"] = {
        "live_matches_seen": len(live_matches),
        "live_matches_with_minute": live_matches_with_minute,
        "live_matches_at_or_after_75": live_matches_75_plus,
        "blocked_incomplete_event_history": late_goal_blocked_incomplete_history,
        "blocked_missing_historical_rates": late_goal_blocked_missing_stats,
        "pre_match_not_evaluated": sum(
            1 for match in matches if _is_upcoming(_status(match))
        ),
        "live_evaluated": sum(
            1 for item in results
            if item.get("scanners", {}).get("Late Goal", {}).get("prediction_type") == "live_75_plus"
        ),
        "live_only": True,
        "minimum_live_minute": 75,
        "evaluated": late_goal_evaluated_count,
    }
    scanner_summary["Late Goal Timing"]["live_diagnostics"] = {
        "evaluated": timing_evaluated_count,
        "blocked_incomplete_event_history": timing_blocked_incomplete_history,
        "blocked_missing_historical_rates": timing_blocked_missing_stats,
        "blocked_unknown_added_time": timing_blocked_unknown_added_time,
        "live_only": True,
        "official_added_time_required_at_or_after_90": True,
        "odds_included": False,
        "scan_cadence_minutes": 30,
    }
    # Expose the strongest evaluated candidate without promoting it to a pick.
    # This makes strict-threshold empty states explainable in the dashboard.
    for scanner_name in ("First Half Goal", "Late Goal", "Late Goal Timing"):
        candidates = [
            item for item in results
            if scanner_name in item.get("scanners", {})
        ]
        if candidates:
            best = max(candidates, key=lambda item: item["scanners"][scanner_name].get("score", 0))
            scanner_summary[scanner_name]["best_score"] = best["scanners"][scanner_name].get("score")
            scanner_summary[scanner_name]["best_match"] = {
                "league": best.get("league"),
                "home_team": best.get("home_team"),
                "away_team": best.get("away_team"),
            }
        else:
            scanner_summary[scanner_name]["best_score"] = None
            scanner_summary[scanner_name]["best_match"] = None
    if late_goal_evaluated_count == 0:
        if live_matches_75_plus == 0:
            scanner_summary["Late Goal"]["evaluation_note"] = (
                "Aucun match en direct à partir de la 75e minute au moment du scan."
            )
        elif late_goal_blocked_incomplete_history:
            scanner_summary["Late Goal"]["evaluation_note"] = (
                "Des matchs étaient éligibles en direct, mais leur historique complet d'événements n'était pas disponible."
            )
        else:
            scanner_summary["Late Goal"]["evaluation_note"] = (
                "Des matchs étaient éligibles en direct, mais les statistiques historiques nécessaires étaient incomplètes."
            )

    for scanner_name in PAUSED_SCANNERS:
        scanner_summary[scanner_name]["evaluation_note"] = "En pause : aucune nouvelle évaluation ni sélection; historique conservé."

    # Keep the provider's kickoff date/time separate from the UTC scan date.
    for item in results:
        item["scan_date_utc"] = date

    LATEST_SCAN = {
        "status": "ok",
        "active_scanners": sorted(ACTIVE_SCANNERS),
        "paused_scanners": sorted(PAUSED_SCANNERS),
        "generated_at": completed_at.isoformat(),
        "scan_started_at": now.isoformat(),
        "prematch_blocked_kickoff": prematch_blocked_kickoff,
        "prematch_expired_during_scan": expired_prematch,
        "source": "PitchAPI",
        "date_utc": date,
        "date_from_utc": dates_to_scan[0],
        "date_to_utc": dates_to_scan[-1],
        "days_scanned": len(dates_to_scan),
        "dates_scanned_utc": dates_to_scan,
        "matches_checked": len(matches),
        "provider_matches_returned_total": provider_matches_count,
        "matches_with_history": len(results),
        "matches_with_scores": len(results),
        "data_quality_summary": {"high": sum(1 for item in results if item.get("data_quality", {}).get("level") == "high"), "medium": sum(1 for item in results if item.get("data_quality", {}).get("level") == "medium"), "low": sum(1 for item in results if item.get("data_quality", {}).get("level") == "low"), "average_score": round(sum(item.get("data_quality", {}).get("score", 0) for item in results) / len(results), 1) if results else None, "note": "Indice indépendant des notes de sélection; aucune pondération modifiée."},
        "selections_count": len(selections),
        "below_threshold_count": len(below_threshold),
        "scanner_summary": scanner_summary,
        "directional_watchlists": {
            market: {str(window): build_directional_watchlist(matches, cache, window, completed_at, market)
                     for window in (10, 20)}
            for market in ("first_half", "late_goal")
        },
        "selections": selections,
        "below_threshold": below_threshold,
        "all_matches": results,
        "errors": errors,
        "history_generated_at": cache.get("generated_at"),
        "leagues_with_complete_event_history": sum(
            1 for value in leagues_cache.values() if value.get("events_complete") is True
        ),
        "leagues_in_cache": len(leagues_cache),
        "threshold": THRESHOLD,
        "xg_used": False,
        "live_snapshots_used": live_calls,
        "note": "BTTS initial actif; méthodes timing en pause temporaire. " + SCAN_NOTE,
    }
    LATEST_SCAN_FETCHED_AT = time.monotonic()
    return LATEST_SCAN

