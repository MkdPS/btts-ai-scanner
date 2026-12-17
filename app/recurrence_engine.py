"""Independent worldwide team recurrence rankings from verified event history.

This module is descriptive only: it never changes the three match-scanner scores.
Missing event histories are excluded from denominators and reduce coverage.
"""
from __future__ import annotations

from typing import Any

WINDOW_MIN_COVERAGE = {10: 8, 20: 15}


def _rate(values: list[bool | None]) -> float | None:
    valid = [value for value in values if isinstance(value, bool)]
    if not valid:
        return None
    return round(sum(valid) * 100.0 / len(valid), 1)


def _window_metrics(recent: list[dict], market: str, window: int) -> dict:
    rows = recent[:window]
    available = [row for row in rows if row.get("event_available") is True]
    scored_key = f"{market}_scored"
    conceded_key = f"{market}_conceded"
    involvement_key = f"{market}_involvement"
    scored = [row.get(scored_key) for row in available]
    conceded = [row.get(conceded_key) for row in available]
    involvement = [row.get(involvement_key) for row in available]
    covered = len(available)
    minimum = WINDOW_MIN_COVERAGE[window]
    return {
        "scored_rate": _rate(scored),
        "conceded_rate": _rate(conceded),
        "involvement_rate": _rate(involvement),
        "window_matches": len(rows),
        "sample_matches": covered,
        "coverage_percent": round(covered * 100.0 / len(rows), 1) if rows else 0.0,
        "minimum_sample": minimum,
        "eligible": len(rows) >= minimum and covered >= minimum,
    }


def build_global_recurrence(cache: dict[str, Any]) -> dict:
    """Build per-league/team 10- and 20-match recurrence profiles."""
    leagues = cache.get("leagues") if isinstance(cache, dict) else None
    if not isinstance(leagues, dict) or not leagues:
        return {
            "status": "unavailable",
            "message": "Le cache historique des championnats est indisponible.",
            "generated_at": cache.get("generated_at") if isinstance(cache, dict) else None,
            "teams_count": 0,
            "eligible_profiles": 0,
            "teams": [],
        }

    teams_out = []
    eligible_profiles = 0
    teams_missing_recent = 0
    for league_id, league in leagues.items():
        if not isinstance(league, dict):
            continue
        teams = league.get("teams") or {}
        if not isinstance(teams, dict):
            continue
        for team_id, team in teams.items():
            if not isinstance(team, dict):
                continue
            raw_recent = team.get("recent_matches")
            if not isinstance(raw_recent, list):
                teams_missing_recent += 1
                continue
            recent = sorted(
                (row for row in raw_recent if isinstance(row, dict)),
                key=lambda row: str(row.get("date") or ""),
                reverse=True,
            )[:20]
            profile = {
                "team_id": str(team.get("team_id") or team_id),
                "team_name": team.get("team_name") or "Équipe inconnue",
                "league_id": str(league.get("league_id") or league_id),
                "league_name": league.get("league_name") or "Championnat inconnu",
                "country": league.get("country"),
                "season": league.get("season"),
                "matches_in_season": team.get("matches", 0),
                "first_half": {},
                "late_goal": {},
            }
            for market in ("first_half", "late_goal"):
                for window in (10, 20):
                    metrics = _window_metrics(recent, market, window)
                    profile[market][str(window)] = metrics
                    if metrics["eligible"]:
                        eligible_profiles += 1
            teams_out.append(profile)

    teams_out.sort(key=lambda row: (row["league_name"], row["team_name"]))
    return {
        "status": "ok" if teams_out else "unavailable",
        "generated_at": cache.get("generated_at"),
        "source": cache.get("source", "historical cache"),
        "xg_used": False,
        "windows": [10, 20],
        "minimum_covered_matches": {"10": 8, "20": 15},
        "teams_count": len(teams_out),
        "eligible_profiles": eligible_profiles,
        "teams_missing_recent_history": teams_missing_recent,
        "notice": "Classement descriptif, indépendant des scores et coefficients des trois scanners. Les matchs sans événements vérifiés ne sont pas comptés comme des 0%.",
        "teams": teams_out,
    }
