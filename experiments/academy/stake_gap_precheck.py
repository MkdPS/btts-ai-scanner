"""Read-only precheck of reviewed strategic gaps, never sporting-stake admission.

Reuse completed-match standings and independent comparisons already obtained
in the current worklist. Do not fetch anything, infer tie-breaks or invent
qualification zones. This is a research priority, not a match decision.
"""
from collections import Counter
from datetime import timedelta
from zoneinfo import ZoneInfo
from app.prospective_audit import timestamp
from . import france_stake_rules_v3 as fr_rules
from . import france_standings_crosscheck as crosscheck
from . import official_standings_v3 as spfl
from . import official_fixtures_v3 as spfl_fixtures

# Premier League title and bottom-three relegation, confirmed by the league's
# own published competition format. European places are deliberately omitted.
ENGLAND_RULES_SOURCE = "https://www.premierleague.com/en/news/58905"
ENGLAND_RULES_SEASON = "2026/2027"
API_SPECS = {spec.league: spec for spec in (crosscheck.FRANCE, crosscheck.ENGLAND)}


def api_rules(league,season,now):
    if league==fr_rules.LEAGUE:
        return fr_rules.approved_rules(league,season,1,now)
    if league==crosscheck.ENGLAND.league and season==ENGLAND_RULES_SEASON and now.date().isoformat()>="2026-12-31":
        return dict(rules_source=ENGLAND_RULES_SOURCE,
                    rules_basis="official_title_and_direct_survival_only",
                    boundaries=[dict(rank=1,kind="title"),dict(rank=17,kind="survival")])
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
                or local["season"]!=season or local["division"]!=1):
            return None
        rows=local["standings"]
        if league in API_SPECS:
            spec=API_SPECS[league]
            rules=api_rules(league,season,now)
            if not rules:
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
        if league==spfl.LEAGUE and season==spfl_fixtures.RULES_SEASON:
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
                       rules_basis="official_title_and_direct_survival_only",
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
        if (row["division"]!=1 or side not in ("home","away") or row["method"] not in ("team_goal","ldem")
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
            if rank_max>rank and row["method"]=="team_goal":
                gap=ordered[rank-1]-p
                gaps.append(dict(kind=boundary["kind"],boundary_rank=rank,direction="gain",
                                 gap_points=gap,gap_eligible=0<=gap<=3))
        status=("potential_gap_calendar_required" if any(v["gap_eligible"] for v in gaps)
                else "outside_reviewed_gaps_only" if gaps else "no_reviewed_eligible_boundary")
        return dict(status=status,admission_use=False,calendar_verified=False,stake_verified=False,
                    league_id=ident["league_id"],season=ident["season"],target_team_id=target,
                    target_points=p,target_rank_min=rank_min,target_rank_max=rank_max,
                    reviewed_boundaries=gaps,rules_source=rules["rules_source"],rules_basis=rules["rules_basis"],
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
    report["stake_gap_research"]=dict(admission_use=False,counts=dict(counts))
    return report
