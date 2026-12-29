"""Source-backed, delegated ordinary Saudi D1 profiles; not weak-opponent proof."""
import json
from .saudi_afc_review import valid_url

ARCHIVE = "docs/saudi-afc-ordinary-review-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_saudi_ordinary_review_2026-12-29"
YEARS = list(range(2021, 2026))
BINDINGS = {
    "Al Fateh FC": ("l_0Lpz1f", "t_1QQ2Rd"),
    "Al-Ettifaq": ("l_0Lpz1f", "t_3ZMZNl"),
}
# The reviewed four association entries per edition include an unsuccessful
# 2021 qualifying entrant. AFC Cup / Challenge League are not silently omitted.
ENTRIES = [[["Al Hilal","AFC_CL"],["Al Nassr FC","AFC_CL"],["Al Ahli","AFC_CL"],["Al Wehda (Makkah)","AFC_CL_QUALIFYING_ONLY"]],[["Al Hilal","AFC_CL"],["Al Shabab","AFC_CL"],["Al-Taawoun","AFC_CL"],["Al-Faisaly","AFC_CL"]],[["Al Hilal","AFC_CL"],["Al Nassr FC","AFC_CL"],["Al Ittihad","AFC_CL"],["Al-Fayha","AFC_CL"]],[["Al Hilal","AFC_CLE"],["Al Nassr FC","AFC_CLE"],["Al Ahli","AFC_CLE"],["Al-Taawoun","AFC_CL2"]],[["Al Hilal","AFC_CLE"],["Al Ahli","AFC_CLE"],["Al Ittihad","AFC_CLE"],["Al Nassr FC","AFC_CL2"]]]
OLDER = {"Al Fateh FC": [8,5,9,13,7], "Al-Ettifaq": [11,4,11,8,5]}
TITLES = {"Al Fateh FC": [2012], "Al-Ettifaq": [1982,1986]}
HOSTS = {"www.the-afc.com", "assets.the-afc.com", "www.rsssf.org"}


def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.is_file() else {}


def verify(d, a, cutoff):
    """No generic AFC inference: exact, non-exception decisions with positive
    completeness evidence for every edition, ranking and seasonal market roster.
    """
    try:
        if (a.get("schema") != "academy-saudi-ordinary-review-v1"
                or a.get("review_date") != DATE or a.get("decision_reference") != REF
                or a.get("production_activation") is not False or cutoff < DATE
                or (d["country"],d["division"]) != ("SA",1)
                or d["expected_seasons"] != YEARS
                or d.get("verified_d1_membership_years") != YEARS
                or d.get("continuous_d1_five_seasons") is not True
                or d.get("final_rank_market_review_ready") is not True
                or d.get("comparable_season_market_years") != YEARS
                or d.get("documented_other_division_years")
                or d.get("division_transition_observations")
                or d.get("automatic_opponent_decision_hold") is not False
                or d.get("recorded_decision") is not None
                or d.get("user_expert_validation") is not None
                or d.get("user_approved_level") is not None or d.get("certified")
                or d.get("sporting_context_observations")
                or d.get("european_qualification_coverage")):
            return None
        from .structural_dossiers_v3 import names
        exact = names("SA",1,d["club"])
        rows = [r for r in a["clubs"] if r["club"] in exact]
        if len(rows) != 1:
            return None
        r = rows[0]
        club = r["club"]
        identity = (r["league_id"], r["team_id"])
        if (identity != BINDINGS.get(club) or r["classification"] != "HORS_TOP"
                or (r["country"],r["division"],r["season"]) != ("SA",1,"2026/2027")
                or sum((x["league_id"],x["team_id"]) == identity for x in a["clubs"]) != 1):
            return None
        finals = sorted([v for v in d["official_final_observations"] + d["secondary_final_observations"]
                         if v["season"] in YEARS],key=lambda v:v["season"])
        if ([v["season"] for v in finals] != YEARS
                or any(v["stage"] != "overall_final" or not 4 < v["rank"] <= 18 for v in finals)
                or [[v["season"],v["rank"]] for v in finals] != r["five_year_ranks"]):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if ([v["season_start"] for v in market] != YEARS
                or any(not 4 < v["rank_min"] <= v["rank_max"] <= v["comparison_clubs"] for v in market)
                or [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market] != r["market_comparisons"]):
            return None
        editions = a["edition_entries"]
        if [v["edition_start"] for v in editions] != YEARS or r["listed_entry_years"] != []:
            return None
        for y, row, expected in zip(YEARS, editions, ENTRIES):
            if (row["edition"] != (str(y) if y < 2023 else f"{y}/{str(y+1)[-2:]}")
                    or row["entries"] != expected or row["coverage"] != "all_saudi_afc_entry_slots_including_qualifying"
                    or len(row["sources"]) < 3 or len(set(row["sources"])) != len(row["sources"])
                    or not all(valid_url(u, HOSTS) for u in row["sources"])
                    or any(name in exact for name, _ in row["entries"])):
                return None
        older = r["older_final_ranks"]
        if ([v["season_start"] for v in older] != list(range(2016,2021))
                or [v["rank"] for v in older] != OLDER[club]
                or any(v["division"] != 1 or v["source_url"] != f"https://www.rsssf.org/tabless/sau{v['season_start']+1}.html" for v in older)
                or sum(v["rank"] <= 4 for v in older) >= 4
                or r["league_title_season_starts"] != TITLES[club]
                or r["title_source_url"] != "https://www.rsssf.org/tabless/sauchamp.html"):
            return None
        return dict(country="SA", division=1, club=club, league_id=r["league_id"],
                    team_id=r["team_id"], season=r["season"], classification="HORS_TOP",
                    scope="documented_opponent_only", profile_basis=REF, review_date=DATE,
                    decision_authority="delegated_review_not_explicit_user_approval",
                    five_final_ranks=[v["rank"] for v in finals],
                    five_market_ranks=[[v["rank_min"],v["rank_max"]] for v in market],
                    listed_qualified_years=[], afc_entry_coverage_years=YEARS,
                    older_final_ranks=older, league_title_season_starts=r["league_title_season_starts"],
                    archive=ARCHIVE, weak_opponent_automatically=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
