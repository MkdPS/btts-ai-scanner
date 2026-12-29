"""Exact, user-approved South African batch; CAF evidence is never UEFA evidence."""
import json

DATE = "2026-12-29"
REF = "user_approved_south_africa_seven_2026-12-29"
ARCHIVE = "docs/south-africa-seven-approved-2026-12-29.json"
PRIOR = "docs/south-africa-seven-pending-expert-2026-12-29.json"
LEAGUE = "l_1Kknkl"
SEASON = "2026/2027"
YEARS = list(range(2021, 2026))
# Explicit scope and approved levels, not a generic exception for any club.
BATCH = {
    "AmaZulu FC": ("t_045IWe", "HORS_TOP", ["CL", None, None, None, None]),
    "Chippa United": ("t_0eVBlY", "HORS_TOP", [None]*5),
    "Kaizer Chiefs": ("t_4HeKLO", "TOP3", [None, None, None, None, "CC"]),
    "Lamontville Golden Arrows": ("t_1qdq3x", "HORS_TOP", [None]*5),
    "Mamelodi Sundowns FC": ("t_0BRF5N", "TOP1", ["CL"]*5),
    "Sekhukhune United": ("t_2ijgrs", "HORS_TOP", [None, None, "CC", "CC", None]),
    "Stellenbosch FC": ("t_04jhPe", "TOP4", [None, None, None, "CC", "CC"]),
}
EXCEPTIONS = {"Kaizer Chiefs", "Stellenbosch FC"}


def load(root):
    paths = [root / ARCHIVE, root / PRIOR]
    if not all(p.is_file() for p in paths):
        return {}
    return {"approved": json.loads(paths[0].read_text()), "prior": json.loads(paths[1].read_text())}


def verify(d, evidence, cutoff, *, top):
    """Match exact approval, five archived ranks/market totals, CAF entry and actual
    campaign evidence. This does not certify a league, a fixture or a weak opponent.
    """
    try:
        decision = d.get("recorded_decision") or {}
        expert = d.get("user_expert_validation") or {}
        club = decision.get("club")
        tid, level, entries = BATCH[club]
        exception = club in EXCEPTIONS
        if (d.get("country"), d.get("division"), d.get("club")) != ("ZA", 1, club):
            return None
        if (cutoff < DATE or d.get("expected_seasons") != YEARS
                or d.get("final_rank_market_review_ready") is not True
                or d.get("continuous_d1_five_seasons") is not True
                or d.get("comparable_season_market_years") != YEARS
                or d.get("division_transition_coverage_years") != YEARS[1:]
                or d.get("division_transition_observations")
                or d.get("european_qualification_coverage") != []
                or top != (level != "HORS_TOP")
                or d.get("user_approved_level") != (level if top else None)
                or decision.get("historical_exception") is not exception):
            return None
        if expert != dict(expert_classification=level, decision_date=DATE,
                          decision_reference=REF, league_id=LEAGUE, team_id=tid, season=SEASON):
            return None
        a, prior = evidence["approved"], evidence["prior"]
        if (a["schema"] != "academy-south-africa-reviewed-profiles-v1"
                or a["decision_date"] != DATE or a["decision_reference"] != REF
                or a["production_activation"] is not False or a["source_archive"] != PRIOR
                or prior["schema"] != "academy-pending-expert-review-v1"
                or prior["classification_status"] != "proposed_not_approved"
                or prior["production_activation"] is not False
                or (prior["country"], prior["division"], prior["provider_id"], prior["provider_season"]) != ("ZA",1,LEAGUE,SEASON)):
            return None
        def exact(rows):
            matches = [r for r in rows if r.get("club")==club or r.get("team_id")==tid]
            return matches[0] if len(matches)==1 and (matches[0]["club"],matches[0]["team_id"])==(club,tid) else None
        entry, base = exact(a["clubs"]), exact(prior["clubs"])
        if (entry is None or base is None or entry["classification"] != level
                or base["proposed_level"].replace(" ", "_") != level):
            return None
        recent = base["recent"]
        if [r["season_start"] for r in recent] != YEARS or [r["caf_listed_entry"] for r in recent] != entries:
            return None
        expected_ranks = [[v["season_start"],v["rank"]] for v in recent]
        finals = sorted([v["season"],v["rank"]] for v in d["official_final_observations"] + d["secondary_final_observations"] if v["season"] in YEARS)
        if finals != expected_ranks:
            return None
        expected_market = [[v["season_start"],v["market_rank_min"],v["market_rank_max"],v["market_eur_million"]] for v in recent]
        market = sorted([v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in d["season_market_comparisons"]
                        if v["historical_roster_matches_archive"] is True and v["effective_date"] is None)
        if market != expected_market or len(market) != 5:
            return None
        rows = a["caf_entries"]
        if [v["season_start"] for v in rows] != YEARS:
            return None
        actual_entries = []
        for v in rows:
            if (v["source_kind"] not in ("competition_record","association_entry_report","official_draw")
                    or not v["sources"] or not all(url.startswith("https://") for url in v["sources"])
                    or len(set(v["CL"]+v["CC"])) != 4 or len(v["CL"]) != 2 or len(v["CC"]) != 2):
                return None
            actual_entries.append("CL" if club in v["CL"] else "CC" if club in v["CC"] else None)
        if actual_entries != entries:
            return None
        campaigns = entry["positive_campaigns"]
        if ([(r["season_start"],r["competition"]) for r in campaigns] != [(y,e) for y,e in zip(YEARS,entries) if e]
                or any(not r["source_url"].startswith("https://") or r["status"] not in ("group_stage","qualifying_only","quarter_final","semi_final","final","winner") for r in campaigns)):
            return None
        common = dict(country="ZA",division=1,club=club,review_date=DATE,decision_reference=REF,
                      five_year_ranks=expected_ranks,market_comparisons=market,
                      continental_participation_years=[r["season_start"] for r in campaigns],
                      caf_initial_entry_absence_years=[y for y,e in zip(YEARS,entries) if e is None],
                      caf_entry_sources=rows,positive_caf_campaigns=campaigns,archive=ARCHIVE)
        if top:
            older = base["older_sporting"]
            title = entry["historical_title_evidence"]
            if ([r["season_start"] for r in older]!=list(range(2016,2021))
                    or any(r["division"] not in (1,2) or type(r["rank"]) is not int or r["rank"]<1 for r in older)
                    or not title or not title["title"] or not title["source_url"].startswith("https://")
                    or not campaigns):
                return None
            if not exception and (sum(rank <= 2 for _,rank in finals) < 4
                            or any(r[1:3]!=[1,1] for r in market) or entries != ["CL"]*5):
                return None
            return common | dict(level=level,provider_league_id=LEAGUE,provider_team_id=tid,
                                 review_basis=REF,scope="club_structural_only",seasons=YEARS,
                                 historical_exception=exception,older_divisional_history=older,
                                 historical_title_evidence=title,europe_participation_years=[])
        if sum(rank<=4 for _,rank in finals)>=4:
            return None
        return common | dict(league_id=LEAGUE,team_id=tid,season=SEASON,classification="HORS_TOP",
                             scope="documented_opponent_only",profile_basis=REF,rank_source="secondary",
                             five_final_ranks=[r[1] for r in finals],five_market_ranks=[r[1:3] for r in market],
                             weak_opponent_automatically=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
