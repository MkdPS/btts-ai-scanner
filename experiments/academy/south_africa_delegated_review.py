"""Exact delegated TS Galaxy profile, without treating HORS_TOP as weak."""
import json
from . import south_africa_review

ARCHIVE = "docs/south-africa-ts-galaxy-delegated-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_ts_galaxy_review_2026-12-29"
YEARS = list(range(2021, 2026))
CLUB = "TS Galaxy FC"
LEAGUE = "l_1Kknkl"
TEAM = "t_18PHQT"
SEASON = "2026/2027"
RANKS = [13, 10, 6, 5, 12]
MARKET = [[2021,9,9,7.75],[2022,11,11,8.7],[2023,12,12,8.35],[2024,8,8,10.2],[2025,10,10,8.05]]
CAF = [
    (["AmaZulu FC","Mamelodi Sundowns FC"],["Orlando Pirates","Marumo Gallants"]),
    (["Cape Town City","Mamelodi Sundowns FC"],["Marumo Gallants","Royal AM"]),
    (["Mamelodi Sundowns FC","Orlando Pirates"],["Sekhukhune United","SuperSport United"]),
    (["Mamelodi Sundowns FC","Orlando Pirates"],["Sekhukhune United","Stellenbosch FC"]),
    (["Mamelodi Sundowns FC","Orlando Pirates"],["Kaizer Chiefs","Stellenbosch FC"]),
]


def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.is_file() else {}


def verify(d, a, caf, cutoff):
    try:
        from .structural_dossiers_v3 import names
        if ((d["country"],d["division"]) != ("ZA",1)
                or CLUB not in names("ZA",1,d["club"])
                or cutoff < DATE or d["expected_seasons"] != YEARS
                or d.get("verified_d1_membership_years") != YEARS
                or d.get("continuous_d1_five_seasons") is not True
                or d.get("final_rank_market_review_ready") is not True
                or d.get("comparable_season_market_years") != YEARS
                or d.get("division_transition_coverage_years") != YEARS[1:]
                or d.get("documented_other_division_years")
                or d.get("division_transition_observations")
                or d.get("automatic_opponent_decision_hold") is not False
                or d.get("recorded_decision") is not None
                or d.get("user_expert_validation") is not None
                or d.get("user_approved_level") is not None or d.get("certified")
                or d.get("sporting_context_observations")
                or d.get("european_qualification_coverage")):
            return None
        if (a["schema"] != "academy-south-africa-delegated-review-v1"
                or a["review_date"] != DATE or a["decision_reference"] != REF
                or a["production_activation"] is not False
                or (a["country"],a["division"],a["club"],a["league_id"],a["team_id"],a["season"],a["classification"])
                != ("ZA",1,CLUB,LEAGUE,TEAM,SEASON,"HORS_TOP")
                or a["caf_entry_archive"] != south_africa_review.ARCHIVE or a["listed_entry_years"] != []):
            return None
        finals = sorted([v for v in d["official_final_observations"] + d["secondary_final_observations"]
                         if v["season"] in YEARS],key=lambda v:v["season"])
        if ([v["season"] for v in finals] != YEARS
                or any(v["stage"] != "overall_final" or not 4 < v["rank"] <= 16 for v in finals)
                or [v["rank"] for v in finals] != RANKS
                or a["five_year_ranks"] != [list(x) for x in zip(YEARS,RANKS)]):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if ([v["season_start"] for v in market] != YEARS
                or any(not 4 < v["rank_min"] <= v["rank_max"] <= v["comparison_clubs"] for v in market)
                or [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market] != MARKET
                or a["market_comparisons"] != MARKET):
            return None
        source = caf["approved"]
        if (source["schema"] != "academy-south-africa-reviewed-profiles-v1"
                or source["decision_reference"] != south_africa_review.REF
                or source["production_activation"] is not False):
            return None
        editions = source["caf_entries"]
        if [v["season_start"] for v in editions] != YEARS:
            return None
        for v,(cl,cc) in zip(editions,CAF):
            if (v["CL"] != cl or v["CC"] != cc or not v["sources"]
                    or not all(url.startswith(("https://www.rsssf.org/","https://www.cafonline.com/","https://supersport.com/","https://farpost.co.za/")) for url in v["sources"])
                    or CLUB in v["CL"] + v["CC"]):
                return None
        older = a["older_history"]
        if ([(r["season_start"],r["division"],r["rank"]) for r in older]
                != [(2016,3,None),(2017,3,None),(2018,2,8),(2019,2,10),(2020,1,9)]
                or any(not r["source_url"].startswith(("https://www.livesoccerscore.co.za/","https://www.rsssf.org/","https://rsssf.org/")) for r in older)):
            return None
        identity = a["identity_history"]
        if (identity["founded"] != 2015 or identity["second_tier_entry_2018"] != "purchased_licence"
                or identity["first_tier_entry_2020"] != "purchased_licence"
                or identity["predecessor_results_inherited"] is not False
                or len(identity["sources"]) != 3):
            return None
        cups = a["cup_history"]
        if ([(r["season_start"],r["competition"],r["result"]) for r in cups]
                != [(2018,"Nedbank Cup","winner"),(2019,"CAF Confederation Cup","playoff_round"),
                    (2023,"Carling Knockout","finalist"),(2025,"Nedbank Cup","finalist")]
                or any(not r["source_url"].startswith(("https://www.nedbankcup.co.za/","https://www.psl.co.za/")) for r in cups)):
            return None
        return dict(country="ZA",division=1,club=CLUB,league_id=LEAGUE,team_id=TEAM,season=SEASON,
                    classification="HORS_TOP",scope="documented_opponent_only",profile_basis=REF,
                    review_date=DATE,decision_authority="delegated_review_not_explicit_user_approval",
                    five_final_ranks=RANKS,five_market_ranks=[r[1:3] for r in MARKET],
                    listed_qualified_years=[],caf_entry_coverage_years=YEARS,older_history=older,
                    cup_history=cups,archive=ARCHIVE,weak_opponent_automatically=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
