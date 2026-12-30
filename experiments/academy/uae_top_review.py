"""Two exact UAE title-contender reviews; the AFC tiers remain distinct."""
import hashlib
import json
from . import uae_ordinary_review as prior

ARCHIVE = "docs/uae-top-delegated-review-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_uae_two_title_contenders_2026-12-29"
YEARS = prior.YEARS
LEAGUE = prior.LEAGUE
SEASON = prior.SEASON
# Digest of the previously reviewed five edition lists, including their source URLs.
ENTRY_DIGEST = "b911da19167073ff6c0473461ddffc6427fbb4445eaf832c2f28c0735b216327"
TITLE_SOURCE = "https://uaeproleague.ae/en/news-and-gallery/champions-of-the-professional-era-a-legacy-of-adnoc-pro-league-excellence"
MERGER_SOURCE = "https://assets.the-afc.com/migration/2/0/2020-afc-champions-league-group-stage-programme#page=9"
TITLE_LIST = "https://www.rsssf.org/tablesu/uaechamp.html"
# Provider ID, exact final ranks, market ranks and totals.
SPECS = {
    "Al Ain": ("t_1atj5j",[1,2,3,5,1],[3,3,1,1,5],[30.67,33.31,53.33,47.39,35.33]),
    "Shabab Al Ahli": ("t_2LeCEz",[5,1,2,1,2],[4,4,5,2,2],[25.4,30.83,27.22,40.9,46.15]),
    "Al Jazira": ("t_1TNOYL",[4,5,8,7,4],[7,5,7,6,1],[21.51,25.84,25.82,33.21,49.08]),
    "Al Wahda": ("t_3yzTAy",[3,3,5,3,5],[2,1,3,4,6],[43.81,49.79,41.97,38.63,34.63]),
    "Al Wasl": ("t_4VQf4g",[6,4,1,4,3],[5,6,4,5,3],[24.73,24.2,34.97,37.9,45.08]),
    "Sharjah": ("t_2Z0zC5",[2,7,4,2,8],[1,2,2,3,4],[51.4,40.53,42.21,39.78,38.35]),
}
OLDER = {
    "Al Ain": [(4,None),(1,None),(4,None),(None,2),(6,None)],
    "Shabab Al Ahli": [(None,None),(5,None),(2,None),(None,1),(3,None)],
}
CAMPAIGNS = {
    "Al Ain": [
        [2021,"AFC_CL","qualifying_only","https://www.the-afc.com/en/club/afc_champions_league/news/foolad_khouzestan_cruise_past_al_ain_to_join_afc_champions_league_group_stage_cast.html"],
        [2023,"AFC_CL","winner","https://www.the-afc.com/en/club/afc_champions_league/news/al_ain_claim_historic_second_title.html"],
        [2024,"AFC_CLE","league_stage","https://www.the-afc.com/en/club/afc_champions_league_elite.html/news/md7-al-ain-fc-uae-1-2-al-rayyan-sc-qat"],
    ],
    "Shabab Al Ahli": [
        [2021,"AFC_CL","group_stage","https://www.the-afc.com/en/club/afc_champions_league/news/group_a_istiklol_leave_it_late_to_seal_dramatic_afc_champions_league_victory_against_shabab_al_ahli.html"],
        [2022,"AFC_CL","round_of_16","https://www.the-afc.com/en/club/afc_champions_league/news/al_hilal_stay_on_course_to_defend_title.html"],
        [2023,"AFC_CL","qualifying_only","https://www.the-afc.com/en/club/afc_champions_league/news/playoff_al_nassr_ksa_4-2_shabab_al_ahli_dubai_uae__1.html"],
        [2024,"AFC_CLE","qualifying_only","https://www.the-afc.com/en/club/afc_champions_league_elite/news/ps2_sassi_strike_sends_al_gharafa_through.html"],
        [2024,"AFC_CL2","quarter_final","https://www.the-afc.com/en/club/afc_champions_league_two.html/news/penalty-shootout-win-takes-sharjah-through"],
        [2025,"AFC_CLE","semi_final","https://www.the-afc.com/en/club/afc_champions_league_elite.html/news/soma-strike-takes-machida-zelvia-into-dream-final"],
    ],
}
TITLES = {"Al Ain":[2011,2012,2014,2017,2021,2025],"Shabab Al Ahli":[2022,2024]}
HOLD = {
    "Al Jazira":"Two top-four finals in five; market first in the latest season but not recurrent.",
    "Al Wahda":"Three top-three finishes, four top-four valuation seasons; conflicting sporting recurrence.",
    "Al Wasl":"Four top-four finishes and one title, but only two top-four valuation seasons.",
    "Sharjah":"Three top-four finishes, five top-four valuation seasons; continental and historical exception needs separate review.",
}

def expected_archive():
    clubs = []
    for club,(tid,ranks,mr,values) in SPECS.items():
        level = "TOP1" if club in CAMPAIGNS else None
        row = dict(club=club,country="AE",division=1,provider_league_id=LEAGUE,provider_team_id=tid,
                   season=SEASON,level=level,five_year_ranks=[[y,r] for y,r in zip(YEARS,ranks)],
                   market_comparisons=[[y,m,m,v] for y,m,v in zip(YEARS,mr,values)],
                   continental_entries=[[y,k] for y,e in zip(YEARS,prior.ENTRIES) for n,k in e if n==club])
        if level:
            row.update(historical_exception=False,professional_title_season_starts=TITLES[club],
                       title_source_url=TITLE_SOURCE,title_list_source_url=TITLE_LIST,
                       campaign_results=CAMPAIGNS[club],
                       older_history=[dict(season_start=y,rank=r,interim_rank=i,
                           stage="pre_merger" if club=="Shabab Al Ahli" and y==2016 else "abandoned" if y==2019 else "overall_final",
                           source_url=MERGER_SOURCE if club=="Shabab Al Ahli" and y==2016 else f"https://www.rsssf.org/tablesu/uae{y+1}.html")
                           for y,(r,i) in zip(range(2016,2021),OLDER[club])])
            if club=="Shabab Al Ahli":
                row["merger_context"]={"year":2017,"predecessor_titles_separate":True,"source_url":MERGER_SOURCE}
        else:
            row["pending_reason"]=HOLD[club]
        clubs.append(row)
    return dict(schema="academy-uae-top-delegated-review-v1",review_date=DATE,decision_reference=REF,
                production_activation=False,afc_entry_archive=prior.ARCHIVE,afc_entry_digest=ENTRY_DIGEST,
                note="Two TOP1 club-only decisions: two domestic titles, four top-four finishes and four top-four seasonal valuation ranks each. Al Ain also won ACL 2023/24; Shabab Al Ahli reached the Elite semifinals 2025/26. No predecessor rank or abandoned season is counted as a final. Four mixed dossiers remain unclassified.",
                clubs=clubs)


def load(root):
    p=root/ARCHIVE
    return {"review":json.loads(p.read_text()) if p.is_file() else {}, "entries":prior.load(root)}



def observed_entry_evidence(registry, country, division, league_id, team_id, club, season, cutoff):
    """Report already reviewed AFC entries, without making a sporting decision.
    Edition starting years are not domestic qualification seasons.
    """
    try:
        from .structural_dossiers_v3 import names, valid_date
        if ((country, division, league_id, season) != ("AE", 1, LEAGUE, SEASON)
                or not valid_date(cutoff) or cutoff < DATE):
            return None
        a = registry["entries"]
        editions = a["edition_entries"]
        if (a["schema"] != "academy-uae-afc-review-v1"
                or a["review_date"] != DATE or a["decision_reference"] != prior.REF
                or a["production_activation"] is not False
                or hashlib.sha256(json.dumps(editions, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest() != ENTRY_DIGEST):
            return None
        bindings = {name: spec[0] for name, spec in {**prior.SPECS, **SPECS}.items()}
        aliases = names(country, division, club)
        rows = [r for r in a["clubs"] if r["club"] in aliases or r["archived_name"] in aliases]
        if len(rows) != 1:
            return None
        row = rows[0]
        if ((row["country"], row["division"], row["league_id"], row["team_id"], row["season"])
                != (country, division, league_id, team_id, season)
                or bindings.get(row["club"]) != team_id
                or sum(r["team_id"] == team_id for r in a["clubs"]) != 1):
            return None
        records = [dict(edition_start=e["edition_start"], entry=entry, sources=e["sources"])
                   for e in editions for name, entry in e["entries"] if name == row["club"]]
        if row["continental_entries"] != [[r["edition_start"], r["entry"]] for r in records]:
            return None
        return dict(archive=prior.ARCHIVE, reviewed_at=DATE, edition_years=YEARS,
                    observed_entries=records, absence_is_not_proof=True, admission_use=False)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None

def verify(d, registry, cutoff):
    try:
        from .structural_dossiers_v3 import names
        a,e=registry["review"],registry["entries"]
        if (a!=expected_archive() or cutoff<DATE or (d["country"],d["division"])!=("AE",1)
                or e["schema"]!="academy-uae-afc-review-v1" or e["production_activation"] is not False
                or e["review_date"]!=DATE
                or hashlib.sha256(json.dumps(e["edition_entries"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()!=ENTRY_DIGEST
                or d["expected_seasons"]!=YEARS or d["verified_d1_membership_years"]!=YEARS
                or d["continuous_d1_five_seasons"] is not True or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"]!=YEARS or d["division_transition_observations"]
                or d["documented_other_division_years"] or d["european_qualification_coverage"]
                or d["sporting_context_observations"] or d["user_approved_level"] is not None
                or d["user_expert_validation"] is not None or d["recorded_decision"] is not None
                or d["automatic_opponent_decision_hold"] is not False or d["certified"]):
            return None
        rows=[r for r in a["clubs"] if r["club"] in names("AE",1,d["club"])]
        if len(rows)!=1 or rows[0]["level"]!="TOP1":
            return None
        r=rows[0]
        finals=sorted([v for v in d["official_final_observations"]+d["secondary_final_observations"] if v["season"] in YEARS],key=lambda v:v["season"])
        if (any(v["stage"]!="overall_final" for v in finals)
                or [[v["season"],v["rank"]] for v in finals]!=r["five_year_ranks"]
                or sum(v["rank"]<=4 for v in finals)!=4 or sum(v["rank"]==1 for v in finals)!=2):
            return None
        market=sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                       and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if ([[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market]!=r["market_comparisons"]
                or sum(v["rank_max"]<=4 for v in market)!=4):
            return None
        entries=r["continental_entries"]
        campaigns=r["campaign_results"]
        main=[y for y,comp,stage,_ in campaigns if stage!="qualifying_only"]
        first_tier=[y for y,comp,stage,_ in campaigns if comp in ("AFC_CL","AFC_CLE") and stage!="qualifying_only"]
        return {**r,"archive":ARCHIVE,"scope":"club_structural_only","review_basis":REF,"review_date":DATE,
                "decision_authority":"delegated_review_not_explicit_user_approval",
                "afc_entry_coverage_years":YEARS,"continental_participation_years":main,
                "afc_first_tier_main_stage_years":first_tier,
                "afc_second_tier_main_stage_years":[y for y,comp,stage,_ in campaigns if comp=="AFC_CL2" and stage!="qualifying_only"],
                "afc_qualifying_only_years":[y for y,k in entries if k=="AFC_CL_QUALIFYING_ONLY"],
                "verified_d1_membership_years":YEARS}
    except (AttributeError,KeyError,TypeError,ValueError):
        return None


# Exact user-approved TOP4, reviewed independently 30 December.
WASL_DATE = "2026-12-30"
WASL_REF = "user_approved_al_wasl_al_nasr_dubai_2026-12-30"
WASL_TITLE_SOURCE = "https://www.uaeproleague.ae/en/news-and-gallery/al-wasl-crowned-2023-24-adnoc-pro-league-champions"
WASL_TITLE_YEARS = [1981,1982,1984,1987,1991,1996,2006,2023]
WASL_OLDER = [(2016,2,"overall_final"),(2017,3,"overall_final"),(2018,9,"overall_final"),(2019,None,"abandoned"),(2020,9,"overall_final")]


USER_TOP3_REF = "user_approved_sharjah_al_wahda_top3_exceptions_2026-12-30"
# Titles below are specifically professional-era titles, not an all-time tally.
USER_REVIEW_SPECS = {
    "Al Wasl": dict(ref=WASL_REF, top=4, exception=False, older=WASL_OLDER, interim=8,
                    entries=[[2024,"AFC_CLE"],[2025,"AFC_CL2"]],
                    title_evidence=dict(titles=8,season_starts=WASL_TITLE_YEARS,
                                        source_url=WASL_TITLE_SOURCE,secondary_source=TITLE_LIST)),
    "Sharjah": dict(ref=USER_TOP3_REF, top=3, exception=True,
                    older=[(2016,9,"overall_final"),(2017,6,"overall_final"),(2018,1,"overall_final"),
                           (2019,None,"abandoned"),(2020,4,"overall_final")], interim=4,
                    entries=[[2021,"AFC_CL"],[2022,"AFC_CL"],[2023,"AFC_CL"],[2024,"AFC_CL2"],[2025,"AFC_CLE"]],
                    title_evidence=dict(titles=1,season_starts=[2018],scope="professional_era",
                                        source_url=TITLE_SOURCE,secondary_source=TITLE_LIST)),
    "Al Wahda": dict(ref=USER_TOP3_REF, top=3, exception=True,
                    older=[(2016,5,"overall_final"),(2017,2,"overall_final"),(2018,3,"overall_final"),
                           (2019,None,"abandoned"),(2020,7,"overall_final")], interim=5,
                    entries=[[2021,"AFC_CL"],[2025,"AFC_CLE"]],
                    title_evidence=dict(titles=1,season_starts=[2009],scope="professional_era",
                                        source_url=TITLE_SOURCE,secondary_source=TITLE_LIST)),
}


def verify_user_wasl(d, registry, cutoff):
    """Compatibility entry point for the existing Al Wasl exact review."""
    if (d.get("recorded_decision") or {}).get("club") != "Al Wasl":
        return None
    return verify_user_review(d, registry, cutoff)


def verify_user_review(d, registry, cutoff):
    """Certify only individually approved UAE decisions against exact evidence."""
    try:
        from .structural_dossiers_v3 import names, valid_date
        decision = d["recorded_decision"]
        club = decision["club"]
        spec = USER_REVIEW_SPECS[club]
        team_id, final_ranks, market_ranks, market_values = SPECS[club]
        level = f"TOP{spec['top']}"
        if (not valid_date(cutoff) or cutoff < WASL_DATE or (d["country"],d["division"]) != ("AE",1)
                or d["user_approved_level"] != level
                or decision["decision_date"] != WASL_DATE or decision["decision_reference"] != spec["ref"]
                or decision["status"] != "user_approved" or decision["top"] != spec["top"]
                or decision["historical_exception"] is not spec["exception"]
                or decision["validation_basis"] != "user_expert" or decision["expert_classification"] != level
                or (decision["league_id"],decision["team_id"],decision["season"]) != (LEAGUE,team_id,SEASON)
                or club not in names("AE",1,d["club"])
                or d["expected_seasons"] != YEARS or d["verified_d1_membership_years"] != YEARS
                or d["continuous_d1_five_seasons"] is not True or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"] != YEARS or d["division_transition_observations"]
                or d["documented_other_division_years"] or d["certified"]):
            return None
        proof = observed_entry_evidence(registry,"AE",1,LEAGUE,team_id,d["club"],SEASON,cutoff)
        if not proof or [[x["edition_start"],x["entry"]] for x in proof["observed_entries"]] != spec["entries"]:
            return None
        row = next(r for r in registry["entries"]["clubs"] if r["club"] == club)
        older = row["older_history"]
        if ([(r["season_start"],r["rank"],r["stage"]) for r in older] != spec["older"]
                or any(r["division"] != 1 or r["source_url"] != f"https://www.rsssf.org/tablesu/uae{r['season_start']+1}.html" for r in older)
                or older[3].get("interim_rank") != spec["interim"] or row["title_source_url"] != TITLE_LIST):
            return None
        finals = sorted([v for v in d["official_final_observations"]+d["secondary_final_observations"]
                         if v["season"] in YEARS],key=lambda v:v["season"])
        ranks = [[v["season"],v["rank"]] for v in finals]
        if (any(v["stage"] != "overall_final" for v in finals) or ranks != row["five_year_ranks"]
                or ranks != [[y,r] for y,r in zip(YEARS,final_ranks)]):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        values = [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market]
        expected = [[y,r,r,v] for y,r,v in zip(YEARS,market_ranks,market_values)]
        if values != expected or values != row["market_comparisons"]:
            return None
        first = [y for y,k in spec["entries"] if k in ("AFC_CL","AFC_CLE")]
        second = [y for y,k in spec["entries"] if k == "AFC_CL2"]
        return dict(club=club,country="AE",division=1,level=level,provider_league_id=LEAGUE,
                    provider_team_id=team_id,seasons=YEARS,review_date=WASL_DATE,
                    review_basis=spec["ref"],decision_authority="explicit_user_approval",
                    historical_exception=spec["exception"],archive=prior.ARCHIVE,scope="club_structural_only",
                    five_year_ranks=ranks,market_comparisons=values,older_history=older,
                    historical_title_evidence=spec["title_evidence"],
                    afc_entry_evidence=proof,afc_first_tier_main_stage_years=first,
                    afc_second_tier_main_stage_years=second,continental_participation_years=sorted(first+second),
                    verified_d1_membership_years=YEARS)
    except (AttributeError,KeyError,TypeError,ValueError,StopIteration):
        return None
