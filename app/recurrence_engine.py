"""Independent recurrence analytics from verified goal-event history.

The recurrence detector is descriptive only and never changes the three
match-scanner scores. Missing event histories are excluded from denominators.
"""
from __future__ import annotations

from typing import Any

WINDOW_MIN_COVERAGE = {10: 8, 20: 15}
VENUE_MIN_COVERAGE = {10: 4, 20: 5}
MIN_CONCORDANCE_INDEX = 70.0
MIN_TEAM_RECURRENCE_RATE = 75.0

CUP_NAME_MARKERS = (
    " cup", "cup ", "copa", "coupe", "pokal", "beker", "coppa",
    "trophy", "shield", "supercopa", "super cup", "knockout",
    "taca", "taça", "kupa", "kupasi", "puchar", "puchar",
)
INTERNATIONAL_COMPETITION_MARKERS = (
    "champions league", "europa league", "conference league",
    "libertadores", "sudamericana", "copa america", "world cup",
    "club world cup", "nations league", "asian cup", "africa cup",
    "afcon", "gold cup", "uefa euro", "continental",
    "olympic", "international friendly", "world qualifier",
)
INTERNATIONAL_COUNTRY_MARKERS = {
    "international", "int", "intl", "world", "international competitions",
    "uefa", "fifa", "conmebol", "concacaf", "caf", "afc", "ofc",
    "europe", "asia", "africa", "south america", "north america",
}

def _is_league_competition(league: dict) -> bool:
    """Keep domestic league competitions; exclude cups and international tournaments.

    Explicit provider cup flags and recognizable international tournament
    names take precedence over generic "league" metadata. Older caches often
    contain only country/name, so ambiguous international competitions are
    rejected using a conservative, transparent fallback.
    """
    if not isinstance(league, dict):
        return False
    for key in ("is_cup", "cup"):
        value = league.get(key)
        if isinstance(value, bool) and value:
            return False

    country = str(
        league.get("country")
        or league.get("country_name")
        or league.get("country_code")
        or ""
    ).strip().lower()
    raw_name = str(league.get("league_name") or league.get("name") or "").strip()
    name = " " + raw_name.lower() + " "

    # PitchAPI labels TFF 1. Lig with country=INT, but the Turkish Football
    # Federation confirms it is Turkey's domestic second-tier league. Override
    # only this exact provider ID + name pair; do not weaken INT filtering.
    provider_league_id = str(league.get("league_id") or league.get("id") or "")
    if provider_league_id == "l_1BFfna" and raw_name.casefold() in {"1. lig", "1.lig"}:
        return True

    if country in INTERNATIONAL_COUNTRY_MARKERS or country.startswith("int-"):
        return False
    if any(marker in name for marker in CUP_NAME_MARKERS):
        return False
    if any(marker in name for marker in INTERNATIONAL_COMPETITION_MARKERS):
        return False

    value = league.get("is_league")
    if isinstance(value, bool):
        return value
    for key in ("competition_type", "type", "format", "kind", "category"):
        value = league.get(key)
        if isinstance(value, str) and value.strip():
            normalized = value.strip().lower().replace("-", "_").replace(" ", "_")
            if any(token in normalized for token in ("cup", "knockout", "tournament", "international")):
                return False
            if normalized in {"league", "domestic_league", "national_league", "division"}:
                return True
    # PitchAPI's current league catalogue does not populate competition_type,
    # is_league or is_cup for the cached competitions. For legacy/provider
    # records, accept a recognized domestic country only after excluding
    # international codes and multilingual cup/tournament name markers above.
    # This fallback is intentionally visible and covered by country-coded cup
    # regression tests; country alone is never sufficient for INT/INT-*.
    return bool(country)


def _rate(values: list[bool | None]) -> float | None:
    valid = [value for value in values if isinstance(value, bool)]
    if not valid:
        return None
    return round(sum(valid) * 100.0 / len(valid), 1)


def _window_metrics(recent: list[dict], market: str, window: int, venue: str | None = None) -> dict:
    rows = recent[:window]
    if venue:
        rows = [row for row in rows if row.get("venue") == venue]
    available = [row for row in rows if row.get("event_available") is True]
    # A goal event can be known to have happened while its credited team is
    # unavailable (for example, an own goal without a usable running score).
    # Such a match may inform involvement, but not scored/conceded recurrence.
    attributed = [
        row for row in available
        if isinstance(row.get(f"{market}_scored"), bool)
        and isinstance(row.get(f"{market}_conceded"), bool)
    ]
    scored = [row.get(f"{market}_scored") for row in attributed]
    conceded = [row.get(f"{market}_conceded") for row in attributed]
    involvement = [row.get(f"{market}_involvement") for row in available]
    covered = len(attributed)
    minimum = VENUE_MIN_COVERAGE[window] if venue else WINDOW_MIN_COVERAGE[window]
    return {
        "scored_rate": _rate(scored),
        "conceded_rate": _rate(conceded),
        "involvement_rate": _rate(involvement),
        "qualified_rates": {
            "scored_rate": _rate(scored) is not None and _rate(scored) >= MIN_TEAM_RECURRENCE_RATE,
            "conceded_rate": _rate(conceded) is not None and _rate(conceded) >= MIN_TEAM_RECURRENCE_RATE,
            "involvement_rate": _rate(involvement) is not None and _rate(involvement) >= MIN_TEAM_RECURRENCE_RATE,
        },
        "window_matches": len(rows),
        "sample_matches": covered,
        "coverage_percent": round(covered * 100.0 / len(rows), 1) if rows else 0.0,
        "minimum_sample": minimum,
        "eligible": covered >= minimum,
        "scope": venue or "all",
    }


def _team_profiles(cache: dict[str, Any]) -> dict[tuple[str, str], tuple[dict, list[dict]]]:
    profiles = {}
    leagues = cache.get("leagues") if isinstance(cache, dict) else None
    if not isinstance(leagues, dict):
        return profiles
    for league_id, league in leagues.items():
        if not isinstance(league, dict) or not _is_league_competition(league):
            continue
        teams = league.get("teams") or {}
        if not isinstance(teams, dict):
            continue
        for team_id, team in teams.items():
            if isinstance(team, dict) and isinstance(team.get("recent_matches"), list):
                profiles[(str(league.get("league_id") or league_id), str(team.get("team_id") or team_id))] = (
                    team,
                    sorted(
                        (row for row in team["recent_matches"] if isinstance(row, dict)),
                        key=lambda row: str(row.get("date") or ""),
                        reverse=True,
                    )[:20],
                )
    return profiles


def _best_team_metrics(recent: list[dict], market: str, window: int, preferred_venue: str) -> dict | None:
    overall = _window_metrics(recent, market, window)
    if not overall["eligible"]:
        return None
    venue = _window_metrics(recent, market, window, preferred_venue)
    if venue["eligible"]:
        return venue
    # Fall back transparently when the recent sample contains too few matches
    # at the team's actual venue; the response explicitly labels this fallback.
    overall["scope"] = "all_fallback"
    return overall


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
    excluded_competitions = 0
    for league_id, league in leagues.items():
        if not isinstance(league, dict):
            continue
        if not _is_league_competition(league):
            excluded_competitions += 1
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
                "home_venue": {},
                "away_venue": {},
            }
            for market in ("first_half", "late_goal"):
                for window in (10, 20):
                    metrics = _window_metrics(recent, market, window)
                    profile[market][str(window)] = metrics
                    if metrics["eligible"]:
                        eligible_profiles += 1
                    profile["home_venue"].setdefault(market, {})[str(window)] = _window_metrics(recent, market, window, "home")
                    profile["away_venue"].setdefault(market, {})[str(window)] = _window_metrics(recent, market, window, "away")
            teams_out.append(profile)

    teams_out.sort(key=lambda row: (row["league_name"], row["team_name"]))
    return {
        "status": "ok" if teams_out else "unavailable",
        "generated_at": cache.get("generated_at"),
        "source": cache.get("source", "historical cache"),
        "xg_used": False,
        "windows": [10, 20],
        "minimum_covered_matches": {"10": 8, "20": 15},
        "minimum_team_recurrence_rate": MIN_TEAM_RECURRENCE_RATE,
        "recurrence_levels": {"10": "recent", "20": "confirmed"},
        "minimum_venue_matches": {"10": 4, "20": 5},
        "teams_count": len(teams_out),
        "eligible_profiles": eligible_profiles,
        "teams_missing_recent_history": teams_missing_recent,
        "excluded_cup_or_international_competitions": excluded_competitions,
        "scope": "domestic_league_competitions_only",
        "notice": "Récurrences calculées uniquement sur les matchs des championnats. Coupes et compétitions internationales exclues. Les matchs sans événements vérifiés ne sont pas comptés comme des 0%.",
        "teams": teams_out,
    }


def build_recurrence_fixtures(
    matches: list[dict], cache: dict[str, Any], market: str = "first_half",
    window: int = 10, metric: str = "scored_rate",
) -> dict:
    """Cross-reference upcoming fixtures with eligible recent team recurrence."""
    if market not in {"first_half", "late_goal"} or window not in {10, 20}:
        raise ValueError("Unsupported recurrence market or window.")
    if metric not in {"scored_rate", "conceded_rate", "involvement_rate"}:
        raise ValueError("Unsupported recurrence metric.")
    profiles = _team_profiles(cache)
    candidates = []
    skipped = 0
    skipped_below_threshold = 0
    for match in matches:
        league = match.get("league") or {}
        league_id = league.get("id") if isinstance(league, dict) else league
        home = match.get("home_team") or {}
        away = match.get("away_team") or {}
        home_id = home.get("id") if isinstance(home, dict) else match.get("home_team_id")
        away_id = away.get("id") if isinstance(away, dict) else match.get("away_team_id")
        if not league_id or not home_id or not away_id:
            skipped += 1
            continue
        home_profile = profiles.get((str(league_id), str(home_id)))
        away_profile = profiles.get((str(league_id), str(away_id)))
        if not home_profile or not away_profile:
            skipped += 1
            continue
        home_team, home_recent = home_profile
        away_team, away_recent = away_profile
        hm = _best_team_metrics(home_recent, market, window, "home")
        am = _best_team_metrics(away_recent, market, window, "away")
        if not hm or not am or hm.get(metric) is None or am.get(metric) is None:
            skipped += 1
            continue

        if metric == "scored_rate":
            home_signal = round((hm["scored_rate"] + am["conceded_rate"]) / 2, 1) if am.get("conceded_rate") is not None else None
            away_signal = round((am["scored_rate"] + hm["conceded_rate"]) / 2, 1) if hm.get("conceded_rate") is not None else None
        elif metric == "conceded_rate":
            home_signal = round((hm["conceded_rate"] + am["scored_rate"]) / 2, 1) if am.get("scored_rate") is not None else None
            away_signal = round((am["conceded_rate"] + hm["scored_rate"]) / 2, 1) if hm.get("scored_rate") is not None else None
        else:
            home_signal = away_signal = None

        if metric == "involvement_rate":
            index = round((hm[metric] + am[metric]) / 2, 1)
            dominant = "Les deux équipes"
        else:
            available_signals = [value for value in (home_signal, away_signal) if value is not None]
            if not available_signals:
                skipped += 1
                continue
            index = max(available_signals)
            dominant = "Équipe à domicile" if home_signal is not None and home_signal >= (away_signal or -1) else "Équipe à l'extérieur"

        # Only sufficiently concordant fixtures belong in this radar. Apply
        # the threshold server-side so excluded rows cannot be consumed by
        # another client or mistaken for eligible candidates.
        if index < MIN_CONCORDANCE_INDEX:
            skipped_below_threshold += 1
            continue

        date_value = match.get("date") or match.get("time_utc")
        candidates.append({
            "match_id": str(match.get("id") or ""),
            "date": date_value,
            "kickoff_time_utc": match.get("time_utc"),
            "league": league.get("name") if isinstance(league, dict) else None,
            "country": league.get("country") if isinstance(league, dict) else None,
            "home_team": home.get("name") if isinstance(home, dict) else match.get("home_team_name"),
            "away_team": away.get("name") if isinstance(away, dict) else match.get("away_team_name"),
            "market": market,
            "window": window,
            "metric": metric,
            "concordance_index": index,
            "unit": "descriptive_index_not_probability",
            "dominant_signal": dominant,
            "home_signal": home_signal,
            "away_signal": away_signal,
            "home_team_rate": hm.get(metric),
            "away_team_rate": am.get(metric),
            "home_sample": hm.get("sample_matches"),
            "away_sample": am.get("sample_matches"),
            "home_coverage": hm.get("coverage_percent"),
            "away_coverage": am.get("coverage_percent"),
            "home_basis": hm.get("scope"),
            "away_basis": am.get("scope"),
        })
    candidates.sort(key=lambda row: (-row["concordance_index"], str(row.get("date") or "")))
    return {
        "status": "ok",
        "market": market,
        "window": window,
        "metric": metric,
        "minimum_concordance_index": MIN_CONCORDANCE_INDEX,
        "fixtures_checked": len(matches),
        "candidates_count": len(candidates),
        "fixtures_below_threshold": skipped_below_threshold,
        "fixtures_without_eligible_team_profiles": skipped,
        "notice": "Indice de concordance descriptif construit à partir des récurrences récentes domicile/extérieur. Ce n'est ni une probabilité ni une sélection de pari et il ne modifie aucun scanner.",
        "fixtures": candidates,
    }
