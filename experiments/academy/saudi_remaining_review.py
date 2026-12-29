"""Exact Saudi ordinary profiles with positive continental participation.

Never turn a documented HORS_TOP opponent into automatic weakness or disparity.
The title contenders with conflicting recurrence remain unclassified.
"""
import hashlib
import json
from . import saudi_ordinary_review as prior

ARCHIVE = "docs/saudi-remaining-four-review-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_saudi_two_documented_opponents_2026-12-29"
YEARS = prior.YEARS
LEAGUE = "l_0Lpz1f"
SEASON = "2026/2027"
ENTRY_DIGEST = "7db1548f69ef46cddbe2144579217e93f5d48b2c082bb816ccdb690087ad5e71"
TITLE_SOURCE = "https://www.rsssf.org/tabless/sauchamp.html"
# Provider IDs, final ranks, full-roster relative market ranks, market totals
# in EUR millions, older (division, final rank) pairs.
SPECS = {
    "Al-Fayha": ("t_2TmqKN","HORS_TOP",[10,11,9,13,10],[10,10,8,13,12],[12.1,11.2,27.01,17.43,17.27],
                 [(2,1),(1,8),(1,12),(1,14),(2,2)]),
    "Al-Taawoun": ("t_4YFW8w","HORS_TOP",[12,5,4,8,6],[7,6,7,8,7],[20.73,22.2,46.45,33.83,42.13],
                   [(1,7),(1,7),(1,3),(1,12),(1,4)]),
    "Al Ittihad": ("t_4BG5Jn",None,[2,1,5,1,5],[4,3,4,4,3],[37.65,85.1,89.95,114.35,161.25],
                   [(1,4),(1,9),(1,10),(1,11),(1,3)]),
    "Al Shabab": ("t_2gdTKw",None,[4,4,8,6,13],[3,4,6,6,8],[38,47.58,56.63,65.15,40.67],
                  [(1,6),(1,10),(1,5),(1,7),(1,2)]),
}
# These are the exact positive observations already present in the AFC archive.
# Additional stage evidence is independent context, not a replacement of the
# source records or a fabricated nonparticipation observation.
CAMPAIGNS = {
    "Al-Fayha": [[2023,"AFC_CL","round_of_16","https://www.the-afc.com/en/club/afc_champions_league/news/r16_al_nassr_ksa_v_al_fayha_ksa_2.html"]],
    "Al-Taawoun": [[2022,"AFC_CL","main_stage","https://assets.the-afc.com/ACL_2022/Downloads/AFC-Champions-League%E2%84%A2-2022-Official-Media-Guide.pdf#page=84"],
                   [2024,"AFC_CL2","semi_final","https://www.the-afc.com/en/club/afc_champions_league_two.html/news/sharjah-strike-late-to-book-final-berth"]],
    "Al Ittihad": [[2023,"AFC_CL","quarter_final","https://www.the-afc.com/en/matches/afc-champions-league/20232024/2420040"],
                   [2025,"AFC_CLE","league_phase","https://www.the-afc.com/en/club/afc_champions_league_elite.html/news/md7-al-ittihad-club-ksa-7-0-al-gharafa-sc-qat"]],
    "Al Shabab": [[2022,"AFC_CL","main_stage","https://www.the-afc.com/en/matches/afc-champions-league/2022/2279607"]],
}
CONTEXT = {
    "Al-Fayha": [
        ["2021/22 King's Cup winner","https://www.the-afc.com/en/more/domestic_leagues/news/al_fayha_upset_al_hilal_to_win_historic_saudi_king%E2%80%99s_cup.html"],
        ["2023/24 AFC Champions League debut, round of 16","https://www.the-afc.com/en/club/afc_champions_league/news/group_a_al_fayha_upstage_pakhtakor_1.html"],
    ],
    "Al-Taawoun": [
        ["2018/19 King's Cup winner","https://www.the-afc.com/en/club/afc_champions_league/news/al_taawoun_stun_al_ittihad_to_win_saudi_king%E2%80%99s_cup.html"],
        ["2020/21 King's Cup finalist","https://www.the-afc.com/en/more/news/al_faisaly_win_historic_saudi_king%E2%80%99s_cup.html"],
        ["2017 AFC Champions League group stage","https://assets.the-afc.com/migration/2/0/2020-afc-champions-league-group-stage-programme#page=12"],
        ["2020 AFC Champions League round of 16","https://www.the-afc.com/en/club/afc_champions_league/news/hamdallah_stars_as_al_nassr_beat_al_taawoun_to_advance_to_afc_champions_league_quarter-finals.html"],
        ["2022 AFC Champions League group stage, second in group D","https://www.the-afc.com/en/club/afc_champions_league/news/group_d_pakhtakor_uzb_v_al_taawoun_fc_ksa__1.html"],
        ["2024/25 AFC Champions League Two semifinal","https://www.the-afc.com/en/club/afc_champions_league_two.html/news/year-in-review-afc-champions-league-two-202425%E2%84%A2"],
    ],
    "Al Ittihad": [
        ["2022/23 Saudi league champion","https://www.the-afc.com/en/more/domestic_leagues/news/west_asia_wrap_al_ittihad_clinch_title_sharjah_win_pro_league_cup_.html"],
        ["2024/25 Saudi league champion","https://www.the-afc.com/en/more/domestic_leagues.html/news/west-asia-wrap-al-ittihad-claim-saudi-pro-league-title-al-wehdat-retain-jordan-fa-cup"],
        ["2004 and 2005 AFC Champions League winner","https://www.the-afc.com/en/club/afc_champions_league/news/tale_of_two_winners_al_hilal_2019_v_al_ittihad_2004-05.html"],
    ],
    "Al Shabab": [
        ["Six league titles; most recent 2011/12","https://www.spl.com.sa/en/news/so-many-strings-to-his-bow-why-al-shabab-opted-for-alguacil"],
    ],
}
HOLD = {"Al Ittihad":"Two league titles and five top-four market seasons, but only three top-four league finishes in five; TOP level or historical exception still needs adjudication.",
        "Al Shabab":"Former champion with three successive top-four finishes across 2020/21–2022/23, then deterioration; historical exception versus HORS_TOP remains unresolved."}


def expected_archive():
    clubs=[]
    for club,(tid,level,ranks,market,values,older) in SPECS.items():
        row=dict(club=club,country="SA",division=1,league_id=LEAGUE,team_id=tid,season=SEASON,
                 classification=level,five_year_ranks=[[y,r] for y,r in zip(YEARS,ranks)],
                 market_comparisons=[[y,m,m,v] for y,m,v in zip(YEARS,market,values)],
                 older_history=[dict(season_start=y,division=d,rank=r,stage="overall_final",
                     source_url=f"https://www.rsssf.org/tabless/sau{y+1}.html") for y,(d,r) in zip(range(2016,2021),older)],
                 continental_entries=[[y,k] for y,e in zip(YEARS,prior.ENTRIES) for n,k in e if n==club],
                 imported_campaigns=CAMPAIGNS[club],additional_context=CONTEXT[club],
                 title_source_url=TITLE_SOURCE)
        if level:
            row.update(league_title_season_starts=[],weak_opponent_automatically=False,
                       historical_exception=False)
        else:
            row["pending_reason"]=HOLD[club]
        clubs.append(row)
    return dict(schema="academy-saudi-remaining-four-review-v1",review_date=DATE,decision_reference=REF,
                production_activation=False,afc_entry_archive=prior.ARCHIVE,afc_entry_digest=ENTRY_DIGEST,
                note="Two exact HORS_TOP club-only reviews, neither with a league title. Positive cup and AFC history retained. Al-Fayha's older D2 finishes are never treated as D1 rankings. Al-Taawoun has one top-four D1 finish in five and three in the ten observed seasons; none of the five market ranks is top four. Two ambiguous title contenders remain unclassified.",
                clubs=clubs)


def load(root):
    p=root/ARCHIVE
    return {"review":json.loads(p.read_text()) if p.is_file() else {},"entries":prior.load(root)}


def verify(d,registry,cutoff):
    try:
        from .structural_dossiers_v3 import names
        a,e=registry["review"],registry["entries"]
        if (a!=expected_archive() or cutoff<DATE or (d["country"],d["division"])!=("SA",1)
                or e["schema"]!="academy-saudi-ordinary-review-v1" or e["production_activation"] is not False
                or e["review_date"]!=DATE
                or hashlib.sha256(json.dumps(e["edition_entries"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()!=ENTRY_DIGEST
                or d["expected_seasons"]!=YEARS or d["verified_d1_membership_years"]!=YEARS
                or d["continuous_d1_five_seasons"] is not True or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"]!=YEARS or d["division_transition_observations"]
                or d["documented_other_division_years"] or d["european_qualification_coverage"]
                or d["user_approved_level"] is not None or d["user_expert_validation"] is not None
                or d["recorded_decision"] is not None or d["automatic_opponent_decision_hold"] is not False
                or d["certified"]):
            return None
        rows=[r for r in a["clubs"] if r["club"] in names("SA",1,d["club"])]
        if len(rows)!=1 or rows[0]["classification"]!="HORS_TOP":
            return None
        r=rows[0]
        finals=sorted([v for v in d["official_final_observations"]+d["secondary_final_observations"] if v["season"] in YEARS],key=lambda v:v["season"])
        if (any(v["stage"]!="overall_final" for v in finals)
                or [[v["season"],v["rank"]] for v in finals]!=r["five_year_ranks"]
                or sum(v["rank"]<=4 for v in finals)>1):
            return None
        market=sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                       and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if ([[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market]!=r["market_comparisons"]
                or any(not 4<v["rank_min"]<=v["rank_max"]<=v["comparison_clubs"] for v in market)):
            return None
        campaigns=sorted([[v["season_start"],v["competition"],v["status"],v["source_url"]] for v in d["sporting_context_observations"]])
        if campaigns!=r["imported_campaigns"]:
            return None
        if ([[y,k] for y,k,_,_ in campaigns]!=r["continental_entries"]
                or sum(v["division"]==1 and v["rank"]<=4 for v in r["older_history"])+sum(v["rank"]<=4 for v in finals)>3):
            return None
        return {**r,"scope":"documented_opponent_only","profile_basis":REF,"review_date":DATE,
                "decision_authority":"delegated_review_not_explicit_user_approval","archive":ARCHIVE,
                "five_final_ranks":[v[1] for v in r["five_year_ranks"]],
                "five_market_ranks":[v[1:3] for v in r["market_comparisons"]],
                "listed_qualified_years":[],"afc_entry_coverage_years":YEARS,
                "afc_first_tier_main_stage_years":[y for y,k,_,_ in campaigns if k in ("AFC_CL","AFC_CLE")],
                "afc_second_tier_main_stage_years":[y for y,k,_,_ in campaigns if k=="AFC_CL2"]}
    except (AttributeError,KeyError,TypeError,ValueError):
        return None
