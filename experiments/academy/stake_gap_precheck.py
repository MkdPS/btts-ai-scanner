"""Read-only precheck of reviewed strategic gaps, never sporting-stake admission.

Reuse completed-match standings and independent comparisons already obtained
in the current worklist. Do not fetch anything, infer tie-breaks or invent
qualification zones. This is a research priority, not a match decision.
"""
from collections import Counter
from datetime import timedelta
from zoneinfo import ZoneInfo
from app.prospective_audit import timestamp
from .protocol_v3 import ldem_gain_allowed
from . import france_stake_rules_v3 as fr_rules
from . import france_standings_crosscheck as crosscheck
from . import official_standings_v3 as spfl
from . import official_fixtures_v3 as spfl_fixtures

# Reviewed 2026/27 domestic boundaries only. European slots can change
# with cup results and UEFA redistributions and are not inferred here.
# The EFL expanded Championship playoffs from four to six clubs this season.
ENGLAND_RULES_SOURCE = "https://www.premierleague.com/en/news/58905"
# The league's March 2026 announcement documents the initial 2027/28
# Champions League allocation: two direct places and a third in qualifying.
# Extra performance places, domestic cup transfers and UEFA adjustments
# are conditional; no rank 4/5/6 European boundary is inferred here.
PORTUGAL_EUROPE_SOURCE = "https://www.ligaportugal.pt/opiniao/1033/o-sexto-lugar-no-ranking-uefa"
# UEFA circular 54 (9 September 2026), enclosure 2: initial 2027/28
# access list. The four highest-ranked associations have CH/N2/N3/N4
# in the Champions League league phase. The PDF is a mirrored copy of
# the UEFA document; UEFA's frozen 2025/26 association ranking corroborates it.
# This is a conservative research boundary, NOT an admission source.
UEFA_INITIAL_ACCESS_SOURCE = "https://rankinguefa.pl/wp-content/uploads/2026/09/20260909_Circular_2026_54_en_enclosure_2_2027-28-access-list.pdf"
UEFA_RANKING_SOURCE = "https://www.uefa.com/nationalassociations/uefarankings/country/?year=2026"
INITIAL_TOP4_UCL = frozenset((crosscheck.ENGLAND.league, crosscheck.SPAIN.league,
                             crosscheck.ITALY.league, crosscheck.GERMANY.league))
RULES_SEASON = "2026/2027"
REVIEWED_ON = "2026-12-31"
# (division, source, basis, boundary ranks/kinds)
DOMESTIC_RULES = {
    # Spanish Segunda: research boundaries only; independent table support
    # must be verified separately before any gap evidence can be emitted.
    "l_3kyHLd": (2, "https://rfef.es/sites/default/files/2026-06/1._CNL_Primera_y_Segunda_Division.pdf",
        "official_domestic_promotion_playoff_and_survival_only", ((2,"promotion"),(6,"playoff"),(18,"survival"))),
    crosscheck.ENGLAND.league: (1, ENGLAND_RULES_SOURCE,
        "official_title_and_direct_survival_only", ((1,"title"),(17,"survival"))),
    crosscheck.SPAIN.league: (1, "https://rfef.es/sites/default/files/2026-06/1._CNL_Primera_y_Segunda_Division.pdf",
        "official_title_and_direct_survival_only", ((1,"title"),(17,"survival"))),
    crosscheck.ITALY.league: (1, "https://images.legaseriea.it/image/private/fl_attachment/prd/aegoankwttfmjaamki5o.pdf#page=43",
        "official_title_and_direct_survival_only", ((1,"title"),(17,"survival"))),
    crosscheck.GERMANY.league: (1, "https://www.bundesliga.com/en/bundesliga/news/how-does-promotion-and-relegation-work-in-the-bundesliga-10645",
        "official_domestic_title_survival_and_playoff_only", ((1,"title"),(15,"survival"),(16,"playoff"))),
    crosscheck.PORTUGAL.league: (1, "https://www.ligaportugal.pt/pages/sobre-a-liga",
        "official_domestic_title_survival_and_playoff_only", ((1,"title"),(15,"survival"),(16,"playoff"))),
    # KNVB's prior rules give direct relegation at 17/18; its 2026/27
    # official schedule expressly confirms the rank-16 relegation playoff.
    # https://www.knvb.nl/nieuws/betaald-voetbal/eredivisie/66189/virtuele-schemas-europees-ticket-en-play-offs
    crosscheck.NETHERLANDS.league: (1, "https://www.knvb.nl/downloads/bestand/30062/definitiefcompetitieprogrammavriendenloterijeredivisie",
        "official_domestic_title_survival_and_playoff_only", ((1,"title"),(15,"survival"),(16,"playoff"))),
    # EFL rules 7.8 and 10.1.2(b) retain two automatic promotion and three
    # relegation positions; the March 2026 change expands only the playoff.
    # https://www.efl.com/documents/efl-handbook.pdf
    crosscheck.CHAMPIONSHIP.league: (2, "https://www.efl.com/news/2026/march/05/efl-statement--sky-bet-championship-play-off-format/",
        "official_domestic_promotion_playoff_and_survival_only", ((2,"promotion"),(8,"playoff"),(21,"survival"))),
}
API_SPECS = {spec.league: spec for spec in crosscheck.SPECS
             if spec.league==fr_rules.LEAGUE or spec.league in DOMESTIC_RULES}


def api_rules(league,season,now):
    if league==fr_rules.LEAGUE:
        return fr_rules.approved_rules(league,season,1,now)
    record=DOMESTIC_RULES.get(league)
    if record and season==RULES_SEASON and now.date().isoformat()>=REVIEWED_ON:
        division,source,basis,boundaries=record
        result=dict(division=division,rules_source=source,rules_basis=basis,
                    boundaries=[dict(rank=rank,kind=kind) for rank,kind in boundaries])
        if league==crosscheck.PORTUGAL.league:
            result.update(european_rules_source=PORTUGAL_EUROPE_SOURCE,
                          rules_basis="official_domestic_and_initial_champions_league_boundaries")
            result["boundaries"].extend([dict(rank=2,kind="champions_league"),
                                         dict(rank=3,kind="champions_league")])
            result["boundaries"].sort(key=lambda b:b["rank"])
        elif league in INITIAL_TOP4_UCL:
            result.update(european_rules_source=UEFA_INITIAL_ACCESS_SOURCE,
                          european_rules_corroboration=UEFA_RANKING_SOURCE,
                          rules_basis="official_domestic_and_initial_champions_league_boundary")
            result["boundaries"].append(dict(rank=4,kind="champions_league"))
            result["boundaries"].sort(key=lambda b:b["rank"])
        return result
    return None


def fresh(value, now):
    stamp=timestamp(value)
    return bool(stamp and stamp<=now and now-stamp<=timedelta(hours=24))


def table_evidence(report, league, season, now):
    """Return exact reviewed table inputs or None; do not promote an API to official."""
    try:
        current=report["current_standings"]
        local=current["leagues"][league]
        if (current.get("status")!="reconstructed" or not fresh(current["as_of"],now)
                or local["season"]!=season):
            return None
        rows=local["standings"]
        if league in API_SPECS:
            spec=API_SPECS[league]
            rules=api_rules(league,season,now)
            if not rules or local["division"]!=rules.get("division",1):
                return None
            api=report[spec.report_key]["independent_api"]
            cached=report[spec.cache_key]
            day=now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()
            if (api.get("source")!=spec.source or api.get("season_explicitly_verified") is not True
                    or api.get("status") not in ("agrees","disagrees") or cached.get("day")!=day
                    or cached.get("season")!=season or cached.get("season_explicitly_verified") is not True
                    or cached.get("observed_at")!=api.get("observed_at") or not fresh(cached["observed_at"],now)):
                return None
            ref=crosscheck.checked_ranks(cached["rows"],spec.size)
            check=crosscheck.compare(rows,ref,spec.size)
            check.update(crosscheck.classify_differences(check,local,now,league))
            if (check["reference_ahead_clubs"] or check["unexplained_difference_clubs"]
                    or any(check[k]!=api.get(k) for k in (
                        "matching_clubs","differences","reference_ahead_clubs",
                        "reviewed_administrative_only_clubs","unexplained_difference_clubs"))
                    or (api["status"]=="agrees")!=(not bool(check["differences"]))):
                return None
            return rows,rules,dict(table_source=api["source"],observed_at=cached["observed_at"],
                archive_as_of=current["as_of"],basis="independent_api_reconciled",
                reviewed_administrative_clubs=check["reviewed_administrative_only_clubs"])
        if league==spfl.LEAGUE and season==spfl_fixtures.RULES_SEASON and local["division"]==1:
            table=report["official_table_crosscheck"]
            if (table.get("status")!="verified" or table.get("official") is not True
                    or table.get("completed_match_reconciled") is not True
                    or table.get("source")!=spfl.SOURCE or table.get("league_id")!=league
                    or table.get("season")!=season or not fresh(table["as_of"],now)):
                return None
            local_by_id=crosscheck.validate(rows,12)
            ref=table["standings"]
            ids=[v["team_id"] for v in ref]
            if (len(ids)!=12 or len(set(ids))!=12 or set(ids)!=set(local_by_id)
                    or any(any(v.get(k)!=local_by_id[v["team_id"]].get(k)
                               for k in ("points","played","goal_difference")) for v in ref)):
                return None
            rules=dict(rules_source=spfl_fixtures.RULES_SOURCE,
                       rules_basis="official_title_conference_and_direct_survival",
                       european_rules_source=spfl_fixtures.SPFL_EUROPE_SOURCE,
                       boundaries=spfl_fixtures.stake_boundaries())
            return rows,rules,dict(table_source=spfl.SOURCE,observed_at=table["as_of"],
                                  archive_as_of=current["as_of"],basis="official_table_reconciled",
                                  reviewed_administrative_clubs=[])
    except (KeyError,TypeError,AttributeError,ValueError):
        return None
    return None


def gap_evidence(row, table, now):
    """Use point-order bounds rather than breaking any ties. An eligible gap
    only means a calendar check is useful, not that a boundary can be crossed."""
    try:
        standings,rules,source=table
        ident=row["research_identity"]
        side=row["side"]
        kick=timestamp(row["kickoff_datetime_utc"])
        if (row["division"]!=rules.get("division",1) or side not in ("home","away") or row["method"] not in ("team_goal","ldem")
                or not kick or not now<kick<=now+timedelta(days=7)):
            return None
        ids={v["team_id"] for v in standings}
        if (ids!=set(row.get("context_roster_ids",[])) or len(ids)!=len(standings)
                or ident["home_team_id"]==ident["away_team_id"]
                or not {ident["home_team_id"],ident["away_team_id"]}<=ids):
            return None
        target=ident[side+"_team_id"]
        points={v["team_id"]:v["points"] for v in standings}
        p=points[target]
        ordered=sorted(points.values(),reverse=True)
        rank_min=1+sum(v>p for v in ordered)
        rank_max=sum(v>=p for v in ordered)
        gaps=[]
        for boundary in rules["boundaries"]:
            rank=boundary["rank"]
            if rank_min<=rank:
                gap=p-ordered[rank]
                gaps.append(dict(kind=boundary["kind"],boundary_rank=rank,direction="defend",
                                 gap_points=gap,gap_eligible=0<=gap<=3))
            if rank_max>rank and (row["method"]=="team_goal" or (row["method"]=="ldem" and ldem_gain_allowed(now.date().isoformat()))):
                gap=ordered[rank-1]-p
                gaps.append(dict(kind=boundary["kind"],boundary_rank=rank,direction="gain",
                                 gap_points=gap,gap_eligible=0<=gap<=3))
        status=("potential_gap_calendar_required" if any(v["gap_eligible"] for v in gaps)
                else "outside_reviewed_gaps_only" if gaps else "no_reviewed_eligible_boundary")
        return dict(status=status,admission_use=False,calendar_verified=False,stake_verified=False,
                    league_id=ident["league_id"],season=ident["season"],target_team_id=target,
                    target_points=p,target_rank_min=rank_min,target_rank_max=rank_max,
                    reviewed_boundaries=gaps,rules_source=rules["rules_source"],rules_basis=rules["rules_basis"],
                    **({"european_rules_source":rules["european_rules_source"]} if "european_rules_source" in rules else {}),
                    **({"european_rules_corroboration":rules["european_rules_corroboration"]} if "european_rules_corroboration" in rules else {}),
                    direct_competitor_ids=sorted(tid for tid,v in points.items() if tid!=target and abs(v-p)<=3),
                    **source)
    except (KeyError,TypeError,AttributeError,ValueError,IndexError):
        return None


def enrich(report,now):
    if report.get("status")!="fresh":
        return report
    tables={}
    counts=Counter()
    for row in report.get("rows",[]):
        if "stake" not in (row.get("missing") or []):
            continue
        ident=row.get("research_identity") or {}
        league,season=ident.get("league_id"),ident.get("season")
        if league not in API_SPECS and league!=spfl.LEAGUE:
            continue
        key=(league,season)
        if key not in tables:
            tables[key]=table_evidence(report,league,season,now)
        evidence=gap_evidence(row,tables[key],now) if tables[key] else None
        if evidence:
            row["stake_gap_precheck"]=evidence
            counts[evidence["status"]]+=1
        else:
            counts["table_or_identity_unverified"]+=1
    from .stake_calendar_priorities import build as calendar_priorities
    report["stake_gap_research"]=dict(admission_use=False,counts=dict(counts),
        calendar_priorities=calendar_priorities(report.get("rows", []), now))
    return report
