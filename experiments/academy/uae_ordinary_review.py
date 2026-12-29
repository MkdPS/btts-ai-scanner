"""Exact delegated UAE D1 structural dossiers; no match or league activation."""
import json
from .saudi_afc_review import valid_url

ARCHIVE = "docs/uae-afc-delegated-review-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_uae_ordinary_review_2026-12-29"
YEARS = list(range(2021, 2026))
LEAGUE = "l_0aEfof"
SEASON = "2026/2027"
HOSTS = {"www.the-afc.com", "assets.the-afc.com", "www.rsssf.org", "rsssf.org"}
# Exact reviewed bindings, rankings, seasonal totals, older division/rank,
# titles, entry history, cup evidence and older AFC campaigns.
SPECS = {
    "Ajman": ["t_06otQF","Ajman",[[2021,7],[2022,6],[2023,9],[2024,10],[2025,7]],[[2021,10,10,13.31],[2022,10,10,16.02],[2023,10,10,19.6],[2024,11,11,15.37],[2025,10,10,14.46]],[[2,1,None],[1,8,None],[1,7,None],[1,None,10],[1,12,None]],[],[],["1983/84 President Cup winner","2012/13 League Cup winner","2016/17 D2 champion"],[]],
    "Kalba": ["t_34hEDE","Al-Ittihad (Kalba)",[[2021,10],[2022,8],[2023,10],[2024,9],[2025,11]],[[2021,11,11,13.05],[2022,9,9,18.27],[2023,8,8,21.57],[2024,8,8,19.63],[2025,9,9,15.25]],[[1,13,None],[2,2,None],[1,11,None],[1,None,11],[1,8,None]],[],[],["2011/12 Vice President Cup finalist"],[]],
    "Khorfakkan": ["t_4bw6WQ","Khor Fakkan",[[2021,11],[2022,10],[2023,12],[2024,8],[2025,9]],[[2021,9,9,15.31],[2022,11,11,13.88],[2023,12,12,15.63],[2024,9,9,17.58],[2025,12,12,12.53]],[[2,7,None],[2,5,None],[2,1,None],[1,None,12],[1,10,None]],[],[],["2018/19 D2 champion"],[]],
    "Al Nasr": ["t_0RxCtA","Al-Nasr (Dubai)",[[2021,8],[2022,9],[2023,6],[2024,6],[2025,6]],[[2021,6,6,23.47],[2022,7,7,21.75],[2023,6,6,26.56],[2024,7,7,22.6],[2025,7,7,30.18]],[[1,6,None],[1,4,None],[1,8,None],[1,None,6],[1,5,None]],[1977,1978,1985],[],["2014/15 President Cup and League Cup winner","2019/20 League Cup winner","2020/21 President Cup and League Cup finalist","2023/24 President Cup finalist"],[[2016,"quarter_final"],[2019,"qualifying_only"]]],
    "Bani Yas": ["t_2XHif7","Bani Yas",[[2021,9],[2022,11],[2023,11],[2024,12],[2025,10]],[[2021,8,8,18.14],[2022,8,8,21.19],[2023,9,9,20.21],[2024,12,12,12.46],[2025,8,8,15.49]],[[1,14,None],[2,1,None],[1,6,None],[1,None,9],[1,2,None]],[],[[2022,"AFC_CL_QUALIFYING_ONLY"]],["1991/92 President Cup winner","2017/18 D2 champion","2020/21 D1 runner-up"],[[2012,"round_of_16"],[2014,"qualifying_entry"]]],
}
ENTRIES = [[["Al Ain","AFC_CL_QUALIFYING_ONLY"],["Al Wahda","AFC_CL"],["Sharjah","AFC_CL"],["Shabab Al Ahli","AFC_CL"]],[["Al Jazira","AFC_CL"],["Bani Yas","AFC_CL_QUALIFYING_ONLY"],["Sharjah","AFC_CL"],["Shabab Al Ahli","AFC_CL"]],[["Al Ain","AFC_CL"],["Sharjah","AFC_CL"],["Shabab Al Ahli","AFC_CL_QUALIFYING_ONLY"]],[["Al Ain","AFC_CLE"],["Al Wasl","AFC_CLE"],["Sharjah","AFC_CL2"],["Shabab Al Ahli","AFC_CLE_QUALIFYING_THEN_CL2"]],[["Al Wahda","AFC_CLE"],["Al Wasl","AFC_CL2"],["Sharjah","AFC_CLE"],["Shabab Al Ahli","AFC_CLE"]]]


def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.is_file() else {}


def verify(d, a, cutoff):
    """Five exact profiles only. Bani Yas's failed qualifier is positive
    entry evidence, but not a group stage appearance. No generic inference.
    """
    try:
        from .structural_dossiers_v3 import names
        if (a["schema"] != "academy-uae-afc-review-v1"
                or a["review_date"] != DATE or a["decision_reference"] != REF
                or a["production_activation"] is not False or cutoff < DATE
                or (d["country"],d["division"]) != ("AE",1)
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
        exact = names("AE",1,d["club"])
        rows = [r for r in a["clubs"] if r["club"] in exact or r["archived_name"] in exact]
        if len(rows) != 1:
            return None
        r = rows[0]
        club = r["club"]
        tid, archived, ranks, market_expected, older_expected, titles, entries, cups, older_afc = SPECS[club]
        identity = (LEAGUE,tid)
        if ((r["league_id"],r["team_id"]) != identity
                or (r["country"],r["division"],r["season"],r["classification"],r["archived_name"])
                != ("AE",1,SEASON,"HORS_TOP",archived)
                or sum((x["league_id"],x["team_id"]) == identity for x in a["clubs"]) != 1):
            return None
        finals = sorted([v for v in d["official_final_observations"] + d["secondary_final_observations"]
                         if v["season"] in YEARS],key=lambda v:v["season"])
        if ([v["season"] for v in finals] != YEARS
                or any(v["stage"] != "overall_final" or not 4 < v["rank"] <= 14 for v in finals)
                or [[v["season"],v["rank"]] for v in finals] != ranks or r["five_year_ranks"] != ranks):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if ([v["season_start"] for v in market] != YEARS
                or any(not 4 < v["rank_min"] <= v["rank_max"] <= v["comparison_clubs"] == 14 for v in market)
                or [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market] != market_expected
                or r["market_comparisons"] != market_expected):
            return None
        editions = a["edition_entries"]
        if [v["edition_start"] for v in editions] != YEARS or r["continental_entries"] != entries:
            return None
        observed_entries = []
        for y, row, expected in zip(YEARS, editions, ENTRIES):
            if (row["edition"] != (str(y) if y < 2023 else f"{y}/{str(y+1)[-2:]}")
                    or row["entries"] != expected or len(row["sources"]) < 3
                    or len(set(row["sources"])) != len(row["sources"])
                    or not all(valid_url(u, HOSTS) for u in row["sources"])):
                return None
            observed_entries.extend([y, kind] for name,kind in row["entries"] if name == club)
        if observed_entries != entries or any(kind != "AFC_CL_QUALIFYING_ONLY" for _,kind in entries):
            return None
        older = r["older_history"]
        if ([v["season_start"] for v in older] != list(range(2016,2021))
                or [[v["division"],v["rank"],v.get("interim_rank")] for v in older] != older_expected
                or any(v["source_url"] != f"https://www.rsssf.org/tablesu/uae{v['season_start']+1}.html"
                       or v["stage"] != ("abandoned" if v["season_start"] == 2019 else "overall_final") for v in older)
                or sum(v["division"] == 1 and v["rank"] is not None and v["rank"] <= 4 for v in older) >= 4
                or r["league_title_season_starts"] != titles
                or r["title_source_url"] != "https://www.rsssf.org/tablesu/uaechamp.html"
                or r["cup_history"] != cups or r["cup_source_url"] != "https://rsssf.org/tablesu/uaecuphist.html"
                or [[v["edition_start"],v["stage"]] for v in r["older_afc_campaigns"]] != older_afc
                or any(not valid_url(v["source_url"], HOSTS) for v in r["older_afc_campaigns"])):
            return None
        return dict(country="AE",division=1,club=club,league_id=LEAGUE,team_id=tid,season=SEASON,
                    classification="HORS_TOP",scope="documented_opponent_only",profile_basis=REF,
                    review_date=DATE,decision_authority="delegated_review_not_explicit_user_approval",
                    five_final_ranks=[r[1] for r in ranks],five_market_ranks=[r[1:3] for r in market_expected],
                    listed_qualified_years=[],afc_qualifying_only_years=[y for y,_ in entries],
                    afc_entry_coverage_years=YEARS,older_history=older,league_title_season_starts=titles,
                    cup_history=cups,older_afc_campaigns=r["older_afc_campaigns"],archive=ARCHIVE,
                    weak_opponent_automatically=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
