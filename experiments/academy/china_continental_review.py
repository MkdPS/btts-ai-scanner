"""Reviewed Chinese D1 club dossiers, not league or match activation."""
import json

ARCHIVE = "docs/china-afc-delegated-review-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_china_structural_review_2026-12-29"
YEARS = list(range(2021, 2026))
LEAGUE = "l_20pNSc"
SEASON = "2026"
TITLES = "https://rsssf.org/tablesc/chinachamp.html"
CUPS = "https://www.rsssf.org/tablesc/chinacuphist.html"
# Exact named reviews; null means that differing signals require further review.
SPECS = {
    "Shanghai Port": ("t_2rZHg4", "TOP1", [2,4,1,1,1], [1,1,1,1,1], [67.68,37.5,39.1,38.31,28.56], [3,2,1,3,4], [2018,2023,2024,2025]),
    "Henan": ("t_2G34Jh", "HORS_TOP", [10,6,10,8,10], [11,5,13,6,10], [11.48,12.08,7.44,12.13,9.09], [13,14,12,8,9], []),
    "Tianjin Jinmen Tiger": ("t_3yOkMc", "HORS_TOP", [12,8,8,6,6], [15,10,11,11,13], [10.25,8.5,8.05,8.03,6.86], [10,13,14,7,10], []),
    "Beijing Guoan": ("t_04DXRm", None, [5,7,6,4,4], [2,8,2,8,3], [33.73,9.15,29.25,11.31,14.01], [5,9,4,2,3], [2009]),
    "Shanghai Shenhua": ("t_2pSgPK", None, [9,10,5,2,2], [7,4,5,4,5], [14.83,13.98,15.48,13.98,12.43], [4,11,7,13,7], [1995]),
    "Shandong Taishan": ("t_498hvg", None, [1,2,2,5,5], [5,3,4,3,4], [21.2,16.63,20.38,16.73,13.23], [14,6,3,5,5], [1999,2006,2008,2010,2021]),
}
# Final entry lists, with withdrawal and qualifying-only explicitly distinct.
ENTRIES = [
    [["Beijing Guoan","AFC_CL"],["Guangzhou FC","AFC_CL"],["Shanghai Port","AFC_CL_QUALIFYING_ONLY"]],
    [["Changchun Yatai","AFC_CL_WITHDRAWN_BEFORE_PLAY"],["Guangzhou FC","AFC_CL"],["Shandong Taishan","AFC_CL"],["Shanghai Port","AFC_CL_WITHDRAWN_BEFORE_PLAY"]],
    [["Shanghai Port","AFC_CL_QUALIFYING_ONLY"],["Shandong Taishan","AFC_CL"],["Wuhan Three Towns","AFC_CL"],["Zhejiang","AFC_CL"]],
    [["Shanghai Port","AFC_CLE"],["Shanghai Shenhua","AFC_CLE"],["Shandong Taishan","AFC_CLE_WITHDRAWN_DURING_PLAY"],["Zhejiang","AFC_CL2"]],
    [["Beijing Guoan","AFC_CL2"],["Chengdu Rongcheng","AFC_CLE"],["Shanghai Port","AFC_CLE"],["Shanghai Shenhua","AFC_CLE"]],
]
SOURCES = [
    ["https://www.the-afc.com/en/club/afc_champions_league/news/latest_update_on_afc_champions_league_east_1.html",
     "https://www.the-afc.com/en/club/afc_champions_league/news/playoff_kaya_fc-iloilo_beat_shanghai_port_fc_to_create_afc_champions_league_history.html",
     "https://www.rsssf.org/tablesa/ascup2021.html"],
    ["https://www.the-afc.com/en/club/afc_champions_league/news/group_stage_cast_finalised_for_2022_afc_champions_league%E2%84%A2_1.html",
     "https://www.the-afc.com/en/club/afc_champions_league/news/latest_update_on_the_afc_champions_league_2022%E2%84%A2_1.html",
     "https://www.the-afc.com/en/club/afc_champions_league/news/latest_update_on_the_afc_champions_league_2022%E2%84%A2.html",
     "https://rsssf.org/tablesa/ascup2022.html"],
    ["https://www.the-afc.com/en/club/afc_champions_league/news/acl_teams_learn_path_to_glory.html",
     "https://www.the-afc.com/en/club/afc_champions_league/news/playoff_shanghai_port_fc_chn_2-3_bg_pathum_united_tha_1.html",
     "https://www.the-afc.com/en/club/afc_cup/news/afccup_group_stage_draw_finalised_.html"],
    ["https://www.the-afc.com/en/club/afc_champions_league_elite/news/aclelite_league_stage_hopefuls_learn_opponents.html",
     "https://www.the-afc.com/en/club/afc_champions_league_two/news/entries_confirmed_for_afc_champions_league_two_2024-25.html",
     "https://www.the-afc.com/en/club/afc_champions_league_elite.html/news/latest-update-on-afc-champions-league-elite%E2%84%A2"],
    ["https://www.the-afc.com/en/more/afc_competitions.html/news/afc-men%25E2%2580%2599s-club-competitions%25E2%2580%2599-202526-line-ups-revealed",
     "https://assets.the-afc.com/2025-26_ACL_Elite/Download/Encl---1%29-ACL-Elite-LS---Draw-Results-%26-Match-Schedule.pdf#page=1"],
]
CONTEXT = {
    "Shanghai Port": ["2024 Chinese FA Cup winner", "2021 Chinese FA Cup finalist",
        "2024/25 AFC Elite round of 16", "2025/26 AFC Elite league stage elimination"],
    "Henan": ["2025 Chinese FA Cup finalist", "2010 AFC Champions League group stage"],
    "Tianjin Jinmen Tiger": ["2011 Chinese FA Cup winner", "2009 AFC Champions League group stage",
        "2011 AFC Champions League round of 16", "2012 AFC Champions League group stage"],
}
CONTEXT_SOURCES = {
    "Shanghai Port": [CUPS,"https://www.the-afc.com/en/matches/afc-champions-league-elite/20242025/2511533",
       "https://www.the-afc.com/en/club/afc_champions_league_elite.html/news/preview-shanghai-port-fc-chn-v-ulsan-hd-fc-kor"],
    "Henan": [CUPS,"https://www.rsssf.org/tablesa/ascup2010.html"],
    "Tianjin Jinmen Tiger": [CUPS,"https://www.the-afc.com/en/more/news/tianjin_teda_chn_1.html",
        "https://www.the-afc.com/en/more/news/stoppage-time_streak_seals_second_title_1.html"],
}


def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.is_file() else {}


def expected_archive():
    clubs = []
    for club,(tid,level,ranks,market,values,older,titles) in SPECS.items():
        clubs.append(dict(club=club, country="CN", division=1, league_id=LEAGUE, team_id=tid,
            season=SEASON, classification=level, historical_exception=False,
            five_year_ranks=list(zip(YEARS,ranks)),
            market_comparisons=[[y,m,m,v] for y,m,v in zip(YEARS,market,values)],
            older_history=[dict(season_start=y,rank=r,stage="overall_final",
                source_url=f"https://www.rsssf.org/tablesc/china{y}.html") for y,r in zip(range(2016,2021),older)],
            league_title_years=titles, title_source_url=TITLES,
            continental_entries=[[y,kind] for y,entries in zip(YEARS,ENTRIES) for name,kind in entries if name==club],
            additional_context=CONTEXT.get(club,[]), additional_sources=CONTEXT_SOURCES.get(club,[])))
    return json.loads(json.dumps(dict(schema="academy-china-afc-delegated-review-v1",
        review_date=DATE,decision_reference=REF,production_activation=False,
        note="Calendar seasons 2021–2025. 2020 uses final placement playoffs, not group-stage ranks. AFC qualifying-only and withdrawals are not main-stage participation. Three ambiguous dossiers are held, not rejected or classified.",
        edition_entries=[dict(edition_start=y,edition=str(y) if y<2023 else f"{y}/{str(y+1)[-2:]}",entries=e,sources=s)
                         for y,e,s in zip(YEARS,ENTRIES,SOURCES)],clubs=clubs)))



def observed_entry_evidence(archive, country, division, league_id, team_id, club, season, cutoff):
    """Report exact existing AFC entries and title history, without classification."""
    try:
        from .structural_dossiers_v3 import names, valid_date
        if ((country,division,league_id,season) != ("CN",1,LEAGUE,SEASON)
                or not valid_date(cutoff) or cutoff < DATE or archive != expected_archive()):
            return None
        rows=[r for r in archive["clubs"] if r["club"] in names("CN",1,club)]
        if len(rows) != 1 or rows[0]["team_id"] != team_id:
            return None
        row=rows[0]
        entries=[dict(edition_start=e["edition_start"],entry=kind,sources=e["sources"])
                 for e in archive["edition_entries"] for name,kind in e["entries"] if name==row["club"]]
        return dict(archive=ARCHIVE,reviewed_at=DATE,edition_years=YEARS,observed_entries=entries,
                    league_title_years=row["league_title_years"],title_source_url=row["title_source_url"],
                    older_history=row["older_history"],absence_is_not_proof=True,admission_use=False)
    except (AttributeError,KeyError,TypeError,ValueError):
        return None


def verify(d, a, cutoff, *, top):
    try:
        from .structural_dossiers_v3 import names
        if (a != expected_archive() or cutoff < DATE or (d["country"],d["division"]) != ("CN",1)
                or d["expected_seasons"] != YEARS or d["verified_d1_membership_years"] != YEARS
                or d["continuous_d1_five_seasons"] is not True or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"] != YEARS or d["division_transition_observations"]
                or d["documented_other_division_years"] or d["european_qualification_coverage"]
                or d["sporting_context_observations"] or d["user_approved_level"] is not None
                or d["user_expert_validation"] is not None or d["recorded_decision"] is not None
                or d["automatic_opponent_decision_hold"] is not False or d["certified"]):
            return None
        rows = [r for r in a["clubs"] if r["club"] in names("CN",1,d["club"])]
        if len(rows) != 1:
            return None
        r = rows[0]
        level = r["classification"]
        if level != ("TOP1" if top else "HORS_TOP"):
            return None
        finals = sorted([v for v in d["official_final_observations"]+d["secondary_final_observations"]
                         if v["season"] in YEARS],key=lambda v:v["season"])
        if (any(v["stage"] != "overall_final" for v in finals)
                or [[v["season"],v["rank"]] for v in finals] != r["five_year_ranks"]):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market] != r["market_comparisons"]:
            return None
        entries = r["continental_entries"]
        actual_main = [y for y,kind in entries if kind in {"AFC_CL","AFC_CLE","AFC_CL2","AFC_CLE_WITHDRAWN_DURING_PLAY"}]
        shared = dict(**r,archive=ARCHIVE,review_date=DATE,decision_authority="delegated_review_not_explicit_user_approval",
                      afc_entry_coverage_years=YEARS,afc_main_stage_years=actual_main,
                      afc_qualifying_only_years=[y for y,kind in entries if kind.endswith("QUALIFYING_ONLY")],
                      afc_withdrawn_before_play_years=[y for y,kind in entries if kind.endswith("WITHDRAWN_BEFORE_PLAY")])
        if top:
            return dict(**shared,level=level,provider_league_id=LEAGUE,provider_team_id=r["team_id"],
                         scope="club_structural_only",review_basis=REF,
                         continental_participation_years=actual_main,verified_d1_membership_years=YEARS)
        return dict(**shared,scope="documented_opponent_only",profile_basis=REF,
                    five_final_ranks=[v[1] for v in r["five_year_ranks"]],
                    five_market_ranks=[v[1:3] for v in r["market_comparisons"]],
                    listed_qualified_years=[],weak_opponent_automatically=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
