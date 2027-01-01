"""Narrow, season-scoped human decisions for recent opposition evidence only.

Does not populate the fixture structural register or the disparity engine.
Auxerre: user approved HORS TOP on 28 December 2026 after the two D2
seasons and three D1 final/market ranks were disclosed.
Levante: user approved HORS TOP on 1 January 2027; use its two actual D1
comparisons and three separately documented D2 seasons only for recent opposition.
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


_LEVANTE = {
    "team_id": "t_0NnBSa",
    "league_id": "l_0ErfuF",
    "season": "2026/2027",
    "club": "Levante",
    "classification": "HORS_TOP",
    "decision_date": "2027-01-01",
    "decision_reference": "user_levante_d1_hors_top_2027-01-01",
    "scope": "recent_opposition_only",
    "archived_club": "Levante UD",
    "d1_comparisons": [
        {
            "season_start": 2021,
            "final_rank": 19,
            "market_rank": 15,
            "eur_m": 77.9,
            "final_source_url": "https://rfef.es/sites/default/files/2023-07/MEMORIA%202022.pdf#page=110",
            "market_source_url": "https://www.transfermarkt.com/laliga/startseite/wettbewerb/ES1/saison_id/2021"
        },
        {
            "season_start": 2025,
            "final_rank": 16,
            "market_rank": 14,
            "eur_m": 113.95,
            "final_source_url": "https://rfef.es/sites/default/files/2026-11/MEMORIA_RFEF_2025-2026_05.11.2026_baja.pdf#page=115",
            "market_source_url": "https://www.transfermarkt.de/laliga/startseite/wettbewerb/ES1/saison_id/2025"
        }
    ],
    "d2_seasons": [
        {
            "season_start": 2022,
            "final_rank": 3,
            "source_url": "https://www.realracingclub.es/partidos/temporada-2022-2023-laliga-smartbank-42-r-racing-club-vs-fc-cartagena"
        },
        {
            "season_start": 2023,
            "final_rank": 8,
            "source_url": "https://rfef.es/sites/default/files/2024-11/MEMORIA_RFEF_2024_Interactivo.pdf#page=127"
        },
        {
            "season_start": 2024,
            "final_rank": 1,
            "source_url": "https://www.realracingclub.es/partidos/temporada-2024-2025-laliga-hypermotion-42-r-racing-club-vs-granada-cf"
        }
    ]
}

# User approval 2027-01-01: Cádiz is an ordinary opponent for the verified
# 12 December Sabadell history only. This is not a D2 structural certificate.
_CADIZ = {
    "team_id": "t_3Z6Ymw", "league_id": "l_3kyHLd", "season": "2026/2027",
    "club": "Cádiz", "archived_club": "Cádiz CF", "classification": "HORS_TOP",
    "decision_date": "2027-01-01",
    "decision_reference": "user_cadiz_recent_sabadell_only_2027-01-01",
    "scope": "recent_opposition_only",
    "recent_game": {
        "subject_team_id":"t_0zUYIo", "match_id":"m_3chH6O", "date":"2026-12-12",
        "venue":"away", "opponent_id":"t_3Z6Ymw", "opponent_name":"Cádiz",
        "goals_for":2, "goals_against":2,
        "official_source":"https://www.cadizcf.com/noticias/empate-en-el-jp-financial-estadio"
    },
    "comparisons": [
        {
            "season_start": 2021,
            "division": 1,
            "final_rank": 17,
            "market_rank": 18,
            "eur_m": 67.8,
            "final_source_url": "https://rfef.es/sites/default/files/2023-07/MEMORIA%202022.pdf#page=110",
            "market_source_url": "https://www.transfermarkt.com/laliga/startseite/wettbewerb/ES1/saison_id/2021",
            "market_source_access": "indexed_full_season_table"
        },
        {
            "season_start": 2022,
            "division": 1,
            "final_rank": 14,
            "market_rank": 20,
            "eur_m": 65.6,
            "final_source_url": "https://rfef.es/sites/default/files/2023-07/MEMORIA_RFEF_2023%20interactivo%20baja.pdf#page=122",
            "market_source_url": "https://www.transfermarkt.fr/laliga/startseite/wettbewerb/ES1/saison_id/2022",
            "market_source_access": "indexed_full_season_table"
        },
        {
            "season_start": 2023,
            "division": 1,
            "final_rank": 18,
            "market_rank": 20,
            "eur_m": 60.7,
            "final_source_url": "https://rfef.es/sites/default/files/2024-11/MEMORIA_RFEF_2024_Interactivo.pdf#page=126",
            "market_source_url": "https://www.transfermarkt.fr/laliga/startseite/wettbewerb/ES1/saison_id/2023",
            "market_source_access": "indexed_full_season_table"
        },
        {
            "season_start": 2024,
            "division": 2,
            "final_rank": 13,
            "market_rank": 9,
            "eur_m": 32.35,
            "final_source_url": "https://www.realracingclub.es/partidos/temporada-2024-2025-laliga-hypermotion-42-r-racing-club-vs-granada-cf",
            "market_source_url": "https://www.transfermarkt.de/laliga2/startseite/wettbewerb/ES2/saison_id/2024",
            "market_source_access": "direct_browser_visible_season_table"
        },
        {
            "season_start": 2025,
            "division": 2,
            "final_rank": 18,
            "market_rank": 15,
            "eur_m": 22.65,
            "final_source_url": "https://rfef.es/sites/default/files/2026-11/MEMORIA_RFEF_2025-2026_05.11.2026_baja.pdf?cb=8c3e3921#page=116",
            "market_source_url": "https://www.transfermarkt.de/laliga2/startseite/wettbewerb/ES2/saison_id/2025",
            "market_source_access": "direct_browser_visible_season_table"
        }
    ]
}


def recent_game_matches(record, game, subject_team_id=None, ident=None):
    """Previous exceptions are season-scoped; Cádiz is additionally game-bound."""
    scope = record.get("recent_game")
    if scope is None:
        return True
    if not isinstance(game,dict):
        return False
    if subject_team_id is not None:
        if subject_team_id != scope["subject_team_id"]:
            return False
    elif (not isinstance(ident,dict) or scope["subject_team_id"] not in
          (ident.get("home_team_id"),ident.get("away_team_id"))):
        return False
    return all(game.get(k)==scope[k] for k in (
        "match_id","date","venue","opponent_id","opponent_name","goals_for","goals_against"))


def _cadiz_evidence(d, r, market_tables, cutoff, game, subject_team_id):
    """Require five actual D1/D2 seasons separately; never infer missing D2 ranks."""
    from .season_market_evidence import for_club
    try:
        if ((d["league_id"],d["season"],d["team_id"],d["club"],d["country"],d["division"]) !=
                (r["league_id"],r["season"],r["team_id"],r["club"],"ES",2)
                or d.get("certified") is True or d.get("ordinary_opponent_profile")
                or d.get("user_approved_level") is not None or d.get("user_expert_validation")
                or d["expected_seasons"] != list(range(2021,2026))
                or d["documented_other_division_years"] != [2021,2022,2023]
                or d["comparable_season_market_years"] != [2024,2025]
                or not recent_game_matches(r,game,subject_team_id)
                or not isinstance(market_tables,list)):
            return None
        path=d["historical_division_path"]
        expected=[(v["season_start"],v["division"],v["final_rank"],v["final_source_url"])
                  for v in r["comparisons"]]
        actual=[(v["season_start"],v["division"],v["rank_in_archived_stage"],v["evidence"]["source_url"])
                for v in path]
        if (actual != expected or any(v["club"]!=r["archived_club"] or
                v["evidence"]["source_type"]!="official_final_table" for v in path)):
            return None
        d1=for_club(market_tables,"ES",1,{r["archived_club"]},[2021,2022,2023],cutoff)
        d2=d.get("season_market_comparisons",[])
        # D1 and D2 ranks are compared only inside their actual league rosters.
        # The D1 rows are the existing indexed archive, not live page readings.
        for division, rows in ((1,d1),(2,d2)):
            good=[m for m in rows if m.get("effective_date") is None
                  and m.get("historical_roster_matches_archive") is True]
            wanted=[v for v in r["comparisons"] if v["division"]==division]
            if sorted(m["season_start"] for m in good)!=[v["season_start"] for v in wanted]:
                return None
            for v in wanted:
                m=next(m for m in good if m["season_start"]==v["season_start"])
                if ((m["club"],m["rank_min"],m["rank_max"],m["eur_m"],m["source_url"],m["source_access"],
                     m["comparison_clubs"])!=(r["archived_club"],v["market_rank"],v["market_rank"],v["eur_m"],
                        v["market_source_url"],v["market_source_access"],20 if division==1 else 22)):
                    return None
        return r
    except (KeyError,TypeError,AttributeError,ValueError,StopIteration):
        return None


def approved(league, season, tid, name, cutoff):
    r = next((r for r in (_AUXERRE, _LEVANTE, _CADIZ) if (league, season, tid, name) ==
              (r["league_id"], r["season"], r["team_id"], r["club"])), None)
    if r is None:
        return None
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(r["decision_date"]):
            return None
    except (TypeError, ValueError):
        return None
    return deepcopy(r)


def evidence(d, league, season, tid, name, cutoff, *, market_tables=None, game=None, subject_team_id=None):
    """Require each case’s actual documented D1 seasons, not an inferred rank."""
    r = approved(league, season, tid, name, cutoff)
    if not r:
        return None
    if r["club"]=="Cádiz":
        return _cadiz_evidence(d,r,market_tables,cutoff,game,subject_team_id)
    try:
        years=[v["season_start"] for v in r["d1_comparisons"]]
        if ((d["league_id"],d["season"],d["team_id"],d["club"],d["division"]) != (league,season,tid,name,1)
                or d.get("certified") is True or d.get("user_approved_level") is not None
                or d.get("expected_seasons") != list(range(2021,2026))
                or d.get("verified_d1_membership_years") != years
                or d.get("comparable_season_market_years") != years):
            return None
        expert=d.get("user_expert_validation") or {}
        if expert and expert.get("expert_classification")!="HORS_TOP":
            return None
        # Levante has an explicit, identity-bound register decision. Require
        # all five positive division memberships; a missing D1 year is not
        # evidence of a D2 season.
        if r["club"] == "Levante":
            expected_expert = {k: r[k] for k in ("league_id","team_id","season","decision_date","decision_reference")}
            expected_expert["expert_classification"] = "HORS_TOP"
            if d.get("country") != "ES" or expert != expected_expert:
                return None
            expected_path = sorted(
                [(v["season_start"],1,v["final_rank"],v["final_source_url"]) for v in r["d1_comparisons"]]
                + [(v["season_start"],2,v["final_rank"],v["source_url"]) for v in r["d2_seasons"]])
            actual_path = d.get("historical_division_path",[])
            if ([(p["season_start"],p["division"],p["rank_in_archived_stage"],p["evidence"]["source_url"])
                 for p in actual_path] != expected_path
                 or any(p["club"] != r["archived_club"]
                        or p["evidence"]["source_type"] not in ("official_final_table","secondary_final_table")
                        for p in actual_path)
                 or d.get("documented_other_division_years") != [2022,2023,2024]):
                return None
        finals=d.get("official_final_observations",[])+d.get("secondary_final_observations",[])
        market=[m for m in d.get("season_market_comparisons",[])
                if m.get("effective_date") is None and m.get("historical_roster_matches_archive") is True]
        if sorted(f["season"] for f in finals)!=years or sorted(m["season_start"] for m in market)!=years:
            return None
        for v in r["d1_comparisons"]:
            f=next(f for f in finals if f["season"]==v["season_start"])
            m=next(m for m in market if m["season_start"]==v["season_start"])
            if (f["rank"]!=v["final_rank"] or f.get("club")!=r.get("archived_club",name) or
                f.get("stage")!="overall_final" or not f.get("source_url","").startswith("https://")
                or (m["rank_min"],m["rank_max"],m["eur_m"])!=(v["market_rank"],v["market_rank"],v["eur_m"])
                or not m.get("source_url","").startswith("https://")
                or (r["club"] == "Levante" and (f["source_url"] != v["final_source_url"]
                    or m["source_url"] != v["market_source_url"] or m.get("club") != r["archived_club"]))):
                return None
        return r
    except (KeyError, TypeError, AttributeError, ValueError, StopIteration):
        return None
