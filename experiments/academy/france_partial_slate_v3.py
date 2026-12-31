"""Revalidate a partly completed LFP round using a prior verified full slate.

Score-only cards never establish finished status or kickoff. A completed
fixture needs exact prior official/provider identity and UTC kickoff, matching
final archive score/date, and inclusion in the fresh reconciled standings.
No synthetic same-day results or match-time estimates.
"""
from collections import Counter
from datetime import timedelta
import re
from app.prospective_audit import timestamp
from .context_v3 import active_registry, verified_fixture
from .france_slate_v3 import PARIS,SOURCE,DAYS,MONTHS,card_kickoff
from .france_stake_rules_v3 import LEAGUE,approved_rules,matches_approval


def verified_source_url(card):
    ident, url = card.get("official_fixture_id"), card.get("source_url")
    if not isinstance(ident,str) or not isinstance(url,str):
        return False
    if re.fullmatch(r"l1_championship_match_\d+",ident):
        return url == "https://ligue1.com/fr/match-sheet/" + ident
    return bool(re.fullmatch(r"\d+",ident) and
                re.fullmatch(r"https://ligue1\.com/fr/match/" + re.escape(ident) + r"/[a-z0-9-]+", url))


def retained_checkpoint(previous,now):
    try:
        p=(previous or {}).get("france_full_slate_evidence")
        s=p["snapshot"];obs=timestamp(p["observed_at"]);asof=timestamp(s["as_of"])
        season=s["season"];f=s["fixtures"];t=s["standings"]
        rules=approved_rules(LEAGUE,season,1,now)
        starts=[timestamp(x["kickoff_datetime_utc"]) for x in f]
        round_id=s["round_id"]
        ids=[x["team_id"] for x in t]
        nr=int(round_id.split(":")[-1])
        if (p["schema"]!="lfp-full-slate-v1" or not rules or not matches_approval(s,now)
            or not obs or not asof or not all(starts) or not asof<=obs<=now
            or obs-asof>timedelta(hours=24) or not obs<min(starts)
            or max(starts)-min(starts)>timedelta(hours=72) or max(starts)<now-timedelta(hours=24)
            or s.get("verified") is not True or s.get("calendar_mode")!="complete_round"
            or s.get("table_source")!=SOURCE or s.get("calendar_source")!=SOURCE
            or round_id!=f"lfp:{season}:{nr}" or not 1<=nr<=34
            or len(f)!=9 or len(ids)!=18 or len(set(ids))!=18
            or Counter(x[k] for x in f for k in ("home_team_id","away_team_id"))!=Counter(ids)
            or len({x["official_fixture_id"] for x in f})!=9 or len({x["match_id"] for x in f})!=9
            or any(x["played"]!=nr-1 for x in t)
            or any(x.get("round_id")!=round_id or x.get("displayed_round")!=f"Journée {nr}"
                   or x.get("status")!="not_started" or not verified_source_url(x)
                   or card_kickoff(x,season,obs)!=k for x,k in zip(f,starts))):
            return None
        return p
    except (TypeError,KeyError,AttributeError,ValueError,IndexError):
        return None


def matching_day(card,kick):
    day=re.fullmatch(r"(\w+) (\d{1,2}) ([\w]+)\.?",card.get("displayed_day",""))
    if not day:return False
    local=kick.astimezone(PARIS)
    return (day[1]==DAYS[local.weekday()] and int(day[2])==local.day and MONTHS.get(day[3])==local.month)


def assemble_partial(table,cards,local,stamp,now,scan_matches,registry,archive,checkpoint):
    try:
        season=local["season"];rules=approved_rules(LEAGUE,season,1,now)
        p=retained_checkpoint({"france_full_slate_evidence":checkpoint},now)
        if not p:return None,"verified_full_slate_checkpoint_required"
        old=p["snapshot"];round_id=old["round_id"];nr=int(round_id.split(":")[-1])
        if (not rules or old["season"]!=season or not stamp<=now or now-stamp>timedelta(hours=24)
            or any(s.get("league_id")==LEAGUE and s.get("season")==season for s in active_registry(registry,now).get("snapshots",[]))):
            return None,"partial_round_context_conflict_or_stale"
        ids=[t["team_id"] for t in table]
        if (len(ids)!=18 or set(ids)!={t["team_id"] for t in old["standings"]}
            or [t["rank"] for t in table]!=list(range(1,19)) or len(cards)!=9
            or Counter(c[k] for c in cards for k in ("home_team_id","away_team_id"))!=Counter(ids)
            or {c["official_fixture_id"] for c in cards}!={v["official_fixture_id"] for v in old["fixtures"]}):
            return None,"partial_round_identity_mismatch"
        if not isinstance(scan_matches,list):return None,"provider_calendar_unavailable"
        archived=list(archive.values()) if isinstance(archive,dict) else archive
        if not isinstance(archived,list):return None,"archive_unavailable"
        counts=Counter(r.get("match_id") for r in scan_matches)
        provider=[r for r in scan_matches if (r.get("research_identity") or {}).get("league_id")==LEAGUE
                  and r["research_identity"].get("season")==season]
        oldby={c["official_fixture_id"]:c for c in old["fixtures"]}
        archive_ids=Counter(r.get("id") for r in archived if isinstance(r,dict))
        archive_by={r["id"]:r for r in archived if isinstance(r,dict) and r.get("id")}
        completed=set();matched=[];deltas={}
        for c in cards:
            prev=oldby[c["official_fixture_id"]];k=timestamp(prev["kickoff_datetime_utc"]);mid=prev["match_id"]
            if (not k or c.get("displayed_round")!=f"Journée {nr}" or not matching_day(c,k)
                or any(c[v]!=prev[v] for v in ("home_team_id","away_team_id","source_url"))):
                return None,"partial_round_card_changed"
            if "displayed_score" in c:
                a=archive_by.get(mid,{})
                if (archive_ids[mid]!=1 or a.get("status")!="finished" or a.get("source_catalogue")!="PitchAPI /leagues"
                    or not k<stamp<=now or a.get("date")!=k.date().isoformat()
                    or a.get("league_id")!=LEAGUE or a.get("season")!=season
                    or any(a.get(v)!=c[v] for v in ("home_team_id","away_team_id"))
                    or [a.get("score_home"),a.get("score_away")]!=c["displayed_score"]
                    or not all(type(a.get(v)) is int and a[v]>=0 for v in ("score_home","score_away"))):
                    return None,"completed_result_not_reconciled"
                # Current standings are independently reconciled by caller.
                # Same-day archive entries are excluded by standings builder.
                if k.date()>=stamp.date():return None,"completed_result_not_in_archive_cutoff"
                completed.update((c["home_team_id"],c["away_team_id"]))
                h,a=c["displayed_score"]
                for team,gf,ga in ((c["home_team_id"],h,a),(c["away_team_id"],a,h)):
                    deltas[team]={"wins":int(gf>ga),"draws":int(gf==ga),"losses":int(gf<ga),
                                  "points":3*int(gf>ga)+int(gf==ga)}
                matched.append(dict(c,match_id=mid,round_id=round_id,status="finished",
                                    included_in_standings=True,kickoff_datetime_utc=k.isoformat()))
            else:
                hits=[r for r in provider if r.get("match_id")==mid]
                if (card_kickoff(c,season,now)!=k or counts[mid]!=1 or len(hits)!=1):
                    return None,"remaining_fixture_mismatch"
                r=hits[0]
                if (r.get("status")!="not_started" or r.get("date_missing_from_provider") is not False
                    or timestamp(r.get("kickoff_datetime_utc"))!=k
                    or any(r["research_identity"].get(v)!=c[v] for v in ("home_team_id","away_team_id"))):
                    return None,"remaining_fixture_mismatch"
                checks=[v for v in registry.get("fixture_checks",[]) if v.get("match_id")==mid]
                if checks and (len(checks)!=1 or not verified_fixture({**r,"division":1},checks[0],now)
                    or checks[0].get("official_fixture_id",c["official_fixture_id"])!=c["official_fixture_id"]):
                    return None,"explicit_fixture_review_conflict"
                matched.append(dict(c,match_id=mid,round_id=round_id,status="not_started",kickoff_datetime_utc=k.isoformat()))
        # No missing/unreconciled match, including postponements and played counts.
        if (not completed or len(completed)==18 or any(t["played"]!=nr-1+int(t["team_id"] in completed) for t in table)):
            return None,"partial_round_played_count_mismatch"
        baseline={t["team_id"]:t for t in old["standings"]}
        if any(t[f]!=baseline[t["team_id"]][f]+deltas.get(t["team_id"],{}).get(f,0)
               for t in table for f in ("wins","draws","losses","points")):
            return None,"partial_round_table_delta_mismatch"
        remaining={v["match_id"] for v in matched if v["status"]=="not_started"}
        last=max(timestamp(v["kickoff_datetime_utc"]) for v in matched)
        upcoming={r.get("match_id") for r in provider if (t:=timestamp(r.get("kickoff_datetime_utc"))) and now<t<=last}
        if upcoming!=remaining:return None,"partial_round_provider_slate_mismatch"
        return dict(league_id=LEAGUE,season=season,division=1,verified=True,as_of=stamp.isoformat(),
                    table_source=SOURCE,calendar_source=SOURCE,calendar_mode="targeted",
                    completed_match_reconciled=True,round_id=round_id,
                    calendar_sources=[c["source_url"] for c in cards],standings=table,fixtures=matched,**rules),"verified_partial_round"
    except (ValueError,TypeError,KeyError,AttributeError,IndexError):
        return None,"invalid_partial_round_evidence"

