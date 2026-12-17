"""Validate historical cache invariants before the cache is committed."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from app.recurrence_engine import _is_league_competition


RATE_PATHS = (
    ("btts_rate",),
    ("first_half", "scored_rate"),
    ("first_half", "conceded_rate"),
    ("first_half", "last5_form"),
    ("late_goal", "scored_rate"),
    ("late_goal", "conceded_rate"),
    ("late_goal", "last5_form"),
    ("home", "first_half_scored_rate"),
    ("home", "first_half_conceded_rate"),
    ("home", "late_scored_rate"),
    ("home", "late_conceded_rate"),
    ("away", "first_half_scored_rate"),
    ("away", "first_half_conceded_rate"),
    ("away", "late_scored_rate"),
    ("away", "late_conceded_rate"),
)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _at_path(data: dict, path: tuple[str, ...]):
    value: Any = data
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _count(value: Any, label: str, errors: list[str], default: int = 0) -> int:
    """Parse a non-negative integer count without letting corrupt cache values crash the audit."""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        errors.append(f"{label}: valeur de comptage invalide.")
        return default
    try:
        number = float(value)
        if not math.isfinite(number) or not number.is_integer() or number < 0:
            raise ValueError
        return int(number)
    except (TypeError, ValueError, OverflowError):
        errors.append(f"{label}: valeur de comptage invalide ({value!r}).")
        return default


def audit_history_cache(cache: dict) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    leagues = cache.get("leagues") if isinstance(cache, dict) else None
    if not isinstance(leagues, dict):
        return {
            "status": "invalid",
            "leagues_count": 0,
            "errors": ["Le cache ne contient pas de dictionnaire 'leagues'."],
            "warnings": [],
        }

    domestic = excluded = incomplete = 0
    teams_count = 0
    matches_processed = 0
    event_expected_total = event_cached_total = event_verified_total = 0

    for league_id, league in leagues.items():
        if not isinstance(league, dict):
            errors.append(f"{league_id}: fiche championnat invalide.")
            continue
        if _is_league_competition(league):
            domestic += 1
        else:
            excluded += 1

        expected = _count(league.get("event_matches_expected"), f"{league_id}: event_matches_expected", errors)
        cached = _count(league.get("event_matches_cached"), f"{league_id}: event_matches_cached", errors)
        # Cached event lists are not necessarily valid: the sync process
        # reconciles each list against the final score and only verified lists
        # contribute to event_coverage_percent and events_complete.
        verified = _count(league.get("event_matches_verified", cached), f"{league_id}: event_matches_verified", errors)
        event_expected_total += expected
        event_cached_total += cached
        event_verified_total += verified
        matches_processed += _count(league.get("matches_processed"), f"{league_id}: matches_processed", errors)

        if expected < 0 or cached < 0 or verified < 0 or cached > expected or verified > cached:
            errors.append(
                f"{league_id}: couverture événements incohérente "
                f"(vérifiés={verified}, en cache={cached}, attendus={expected})."
            )
        expected_percent = round(verified * 100.0 / expected, 2) if expected else 0.0
        actual_percent = _number(league.get("event_coverage_percent"))
        if actual_percent is None or not 0 <= actual_percent <= 100:
            errors.append(f"{league_id}: pourcentage de couverture invalide.")
        elif abs(actual_percent - expected_percent) > 0.11:
            errors.append(f"{league_id}: pourcentage de couverture différent du nombre d'historiques vérifiés.")
        if expected and verified < expected:
            incomplete += 1
        if league.get("events_complete") is True and (not expected or verified != expected):
            errors.append(f"{league_id}: events_complete est vrai malgré une couverture vérifiée partielle.")

        teams = league.get("teams")
        if not isinstance(teams, dict):
            errors.append(f"{league_id}: dictionnaire des équipes absent.")
            continue
        for team_id, team in teams.items():
            teams_count += 1
            if not isinstance(team, dict):
                errors.append(f"{league_id}/{team_id}: fiche équipe invalide.")
                continue

            played = _count(team.get("matches"), f"{league_id}/{team_id}: matches", errors)
            home = team.get("home") if isinstance(team.get("home"), dict) else {}
            away = team.get("away") if isinstance(team.get("away"), dict) else {}
            home_played = _count(home.get("matches"), f"{league_id}/{team_id}: home.matches", errors)
            away_played = _count(away.get("matches"), f"{league_id}/{team_id}: away.matches", errors)
            if played < 0 or home_played < 0 or away_played < 0:
                errors.append(f"{league_id}/{team_id}: nombre de matchs négatif.")
            if home_played + away_played != played:
                errors.append(f"{league_id}/{team_id}: domicile + extérieur ne correspond pas au total.")

            recent = team.get("recent_matches")
            if not isinstance(recent, list):
                errors.append(f"{league_id}/{team_id}: historique récent absent ou invalide.")
                recent = []
            if len(recent) > 20:
                errors.append(f"{league_id}/{team_id}: plus de 20 matchs récents conservés.")
            dates = []
            for index, row in enumerate(recent):
                row_label = f"{league_id}/{team_id}: recent_matches[{index}]"
                if not isinstance(row, dict):
                    errors.append(f"{row_label}: entrée d'historique invalide.")
                    continue
                date_value = row.get("date")
                if not isinstance(date_value, str) or len(date_value) < 10:
                    errors.append(f"{row_label}: date absente ou invalide.")
                else:
                    dates.append(date_value)
                if row.get("venue") not in {"home", "away"}:
                    errors.append(f"{row_label}: lieu du match doit être home ou away.")
                event_available = row.get("event_available")
                if not isinstance(event_available, bool):
                    errors.append(f"{row_label}: event_available doit être booléen.")
                elif event_available is False and any(
                    row.get(metric) is not None
                    for metric in (
                        "first_half_scored", "first_half_conceded", "first_half_involvement",
                        "late_goal_scored", "late_goal_conceded", "late_goal_involvement",
                    )
                ):
                    errors.append(
                        f"{row_label}: event_available est faux mais des indicateurs sont renseignés."
                    )
                for metric in (
                    "first_half_scored", "first_half_conceded", "first_half_involvement",
                    "late_goal_scored", "late_goal_conceded", "late_goal_involvement",
                ):
                    value = row.get(metric)
                    if value is not None and not isinstance(value, bool):
                        errors.append(f"{row_label}: indicateur {metric} doit être booléen ou nul.")
                    if event_available is False and value is not None:
                        errors.append(f"{row_label}: indicateur {metric} renseigné sans événement vérifié.")
                    if event_available is True and metric.endswith("_involvement") and not isinstance(value, bool):
                        errors.append(f"{row_label}: indicateur {metric} absent malgré des événements vérifiés.")
            if dates != sorted(dates, reverse=True):
                errors.append(f"{league_id}/{team_id}: historique récent non trié du plus récent au plus ancien.")

            for rate_path in RATE_PATHS:
                value = _at_path(team, rate_path)
                if value is None:
                    continue
                number = _number(value)
                if number is None or not 0 <= number <= 100:
                    errors.append(f"{league_id}/{team_id}: taux invalide ({'.'.join(rate_path)}).")

            for market in ("first_half", "late_goal"):
                stats = team.get(market) if isinstance(team.get(market), dict) else {}
                sample = _count(stats.get("sample_matches"), f"{league_id}/{team_id}: {market}.sample_matches", errors)
                if sample < 0 or sample > played:
                    errors.append(f"{league_id}/{team_id}: échantillon {market} hors limites.")
                last5_window = _count(stats.get("last5_window_matches"), f"{league_id}/{team_id}: {market}.last5_window_matches", errors)
                last5_events = _count(stats.get("last5_event_matches"), f"{league_id}/{team_id}: {market}.last5_event_matches", errors)
                if not 0 <= last5_events <= last5_window <= 5:
                    errors.append(f"{league_id}/{team_id}: couverture des cinq derniers matchs invalide ({market}).")
                if stats.get("last5_form") is not None and (last5_window != 5 or last5_events != 5):
                    errors.append(f"{league_id}/{team_id}: forme {market} calculée sans cinq historiques complets.")

            for venue_name, venue, venue_played in (
                ("home", home, home_played), ("away", away, away_played)
            ):
                for sample_key in ("first_half_sample_matches", "late_sample_matches"):
                    sample = _count(venue.get(sample_key), f"{league_id}/{team_id}: {venue_name}.{sample_key}", errors)
                    if sample < 0 or sample > venue_played:
                        errors.append(f"{league_id}/{team_id}: échantillon {venue_name}/{sample_key} hors limites.")

    if incomplete:
        warnings.append(f"{incomplete} championnat(s) ont un historique d'événements incomplet.")
    if excluded:
        warnings.append(f"{excluded} compétition(s) exclues des profils de championnat (coupes, internationales ou ambiguës).")

    return {
        "status": "ok" if not errors else "invalid",
        "generated_at": cache.get("generated_at"),
        "leagues_count": len(leagues),
        "domestic_leagues_count": domestic,
        "excluded_competitions_count": excluded,
        "teams_count": teams_count,
        "matches_processed": matches_processed,
        "event_matches_expected": event_expected_total,
        "event_matches_cached": event_cached_total,
        "event_matches_verified": event_verified_total,
        "event_coverage_percent": round(event_verified_total * 100.0 / event_expected_total, 2) if event_expected_total else 0.0,
        "leagues_with_incomplete_event_history": incomplete,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    path = Path("data/history.json")
    if not path.exists():
        print(json.dumps({"status": "invalid", "errors": ["data/history.json introuvable."]}, ensure_ascii=False))
        return 1
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "invalid", "errors": [str(exc)]}, ensure_ascii=False))
        return 1
    result = audit_history_cache(cache)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
