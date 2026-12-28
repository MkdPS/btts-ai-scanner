"""Narrow, season-scoped human decisions for recent opposition evidence only.

Does not populate the fixture structural register or the disparity engine.
Auxerre: user approved HORS TOP on 28 December 2026 after the two D2
seasons and three D1 final/market ranks were disclosed.
"""
from copy import deepcopy
from datetime import date

_AUXERRE = {
    "team_id": "t_2Vc7mg",
    "league_id": "l_3FJFUl",
    "season": "2026/2027",
    "club": "Auxerre",
    "classification": "HORS_TOP",
    "decision_date": "2026-12-28",
    "decision_reference": "user_auxerre_recent_opposition_only_2026-12-28",
    "scope": "recent_opposition_only",
    "d1_comparisons": [
        {"season_start": 2022, "final_rank": 17, "market_rank": 18, "eur_m": 54.8},
        {"season_start": 2024, "final_rank": 11, "market_rank": 14, "eur_m": 86.9},
        {"season_start": 2025, "final_rank": 15, "market_rank": 15, "eur_m": 122.0},
    ],
    "d2_seasons": [
        {"season_start": 2021, "source_url": "https://www.aja.fr/la-saison-en-chiffres/"},
        {"season_start": 2023, "source_url": "https://www.aja.fr/laja-sacree-championne-de-ligue-2-bkt/"},
    ],
}


def approved(league, season, tid, name, cutoff):
    r = _AUXERRE
    if (league, season, tid, name) != (r["league_id"], r["season"], r["team_id"], r["club"]):
        return None
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(r["decision_date"]):
            return None
    except (TypeError, ValueError):
        return None
    return deepcopy(r)


def evidence(d, league, season, tid, name, cutoff):
    """Require the actual documented three D1 seasons, not an inferred rank."""
    r = approved(league, season, tid, name, cutoff)
    if not r:
        return None
    try:
        if ((d["league_id"],d["season"],d["team_id"],d["club"],d["division"]) != (league,season,tid,name,1)
                or d.get("certified") is True or d.get("user_approved_level") is not None
                or d.get("expected_seasons") != list(range(2021,2026))
                or d.get("verified_d1_membership_years") != [2022,2024,2025]
                or d.get("comparable_season_market_years") != [2022,2024,2025]):
            return None
        expert=d.get("user_expert_validation") or {}
        if expert and expert.get("expert_classification")!="HORS_TOP":
            return None
        finals=d.get("official_final_observations",[])+d.get("secondary_final_observations",[])
        market=[m for m in d.get("season_market_comparisons",[])
                if m.get("effective_date") is None and m.get("historical_roster_matches_archive") is True]
        years=[v["season_start"] for v in r["d1_comparisons"]]
        if sorted(f["season"] for f in finals)!=years or sorted(m["season_start"] for m in market)!=years:
            return None
        for v in r["d1_comparisons"]:
            f=next(f for f in finals if f["season"]==v["season_start"])
            m=next(m for m in market if m["season_start"]==v["season_start"])
            if (f["rank"]!=v["final_rank"] or f.get("club")!=name or
                f.get("stage")!="overall_final" or not f.get("source_url","").startswith("https://")
                or (m["rank_min"],m["rank_max"],m["eur_m"])!=(v["market_rank"],v["market_rank"],v["eur_m"])
                or not m.get("source_url","").startswith("https://")):
                return None
        return r
    except (KeyError, TypeError, AttributeError, ValueError, StopIteration):
        return None
