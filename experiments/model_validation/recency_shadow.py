"""Independent, frozen BTTS recency/DC prospective comparison.

Use the same archive revision as the scanner's generated history, and verify
its reconstructed scoring inputs before allowing a prospective observation.
No data calls, production prediction changes, or retrospective enrollment.
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.engine import btts_probability
from app.historical_stats import build_team_history,btts_inputs
from app.prospective_audit import timestamp
from experiments.model_validation.chronological import clean_archive,metrics
from experiments.model_validation.dixon_coles import (
    btts_probability_dc, recency_lambdas, regularized_lambdas,
)
from experiments.model_validation import shadow

PROTOCOL="btts-recency-shadow-v1"
START=datetime(2026,12,19,21,42,tzinfo=timezone.utc)
MAX_HISTORY_AGE=timedelta(hours=72)
RHO_RECENT=-.032  # Frozen from the pre-November fit; never refit here.
MODELS=("current","league_rate","smoothed_poisson","recent_poisson","dc_recent","calibrated_current")
IDENTITY=("league_id","season","home_team_id","away_team_id")


def empty_state():
    return {"protocol":PROTOCOL,"observations":{}}


def identity_ok(identity):
    return (isinstance(identity,dict) and all(isinstance(identity.get(k),str) and identity[k].strip()
        for k in IDENTITY) and identity["home_team_id"]!=identity["away_team_id"])


def validate_state(state):
    if not isinstance(state,dict) or state.get("protocol")!=PROTOCOL:
        raise ValueError("Invalid recency shadow state; refuse to overwrite")
    shadow.validate_state({"protocol":shadow.PROTOCOL,"observations":state.get("observations")})
    for row in state["observations"].values():
        recorded=timestamp(row["captured_at"])
        historical=timestamp(row.get("history_generated_at"))
        if (row["market"]!="BTTS" or recorded<START or not historical
            or historical>timestamp(row["scan_generated_at"])
            or recorded-historical>MAX_HISTORY_AGE or not identity_ok(row.get("research_identity"))
            or not shadow.valid_source_commit(row.get("archive_commit"))
            or not all(shadow.finite_score(row.get(k)) for k in MODELS)):
            raise ValueError("Invalid recency observation")
        for model,lambda_key,rho in (("smoothed_poisson","lambda_regular",0.),
                                     ("recent_poisson","lambda_recent",0.),
                                     ("dc_recent","lambda_recent",RHO_RECENT)):
            try:
                lambdas=row[lambda_key]
                if not isinstance(lambdas,list) or len(lambdas)!=2 or not all(type(v) in (float,int) for v in lambdas):
                    raise ValueError("Invalid frozen intensities")
                predicted=btts_probability_dc(*lambdas,rho)
            except (TypeError,KeyError,ValueError,OverflowError) as exc:
                raise ValueError("Invalid frozen recency model") from exc
            if row[model]!=predicted:
                raise ValueError("Frozen candidate score changed")


def samples(home,away):
    return {"home_team_matches":home.get("matches"),"away_team_matches":away.get("matches"),
            "home_venue_matches":home.get("home",{}).get("matches"),
            "away_venue_matches":away.get("away",{}).get("matches")}


def capture(state,scan,ledger,archive,cache,source_commit,archive_commit,now):
    validate_state(state)
    if now.tzinfo is None or now<START or not shadow.valid_source_commit(archive_commit):
        raise ValueError("Invalid experiment clock or archive commit")
    # Reuse the frozen calibration cohort's admission rules without modifying it.
    eligible=shadow.empty_state()
    base_summary=shadow.capture(eligible,scan,ledger,source_commit,now)
    excluded=Counter()
    scanned=timestamp(scan.get("scan_started_at"))
    generated=timestamp(scan.get("history_generated_at"))
    if (not isinstance(cache,dict) or not isinstance(cache.get("leagues"),dict)
        or not scanned or not generated or timestamp(cache.get("generated_at"))!=generated
        or generated>scanned or now-generated>MAX_HISTORY_AGE):
        return {"new":0,"excluded":{"history_revision_mismatch_or_stale":1},"source_admission":base_summary}
    if not isinstance(archive,(dict,list)):
        raise ValueError("Invalid archive")
    rows=list(archive.values()) if isinstance(archive,dict) else archive
    known_ids={r.get("id") for r in rows if isinstance(r,dict) and isinstance(r.get("id"),str)}
    # Date-only archive: exclude the entire UTC scan day and any later days.
    # This intentionally abstains when a production cache includes a same-day result.
    cutoff=(scanned.astimezone(timezone.utc).date()-timedelta(days=1)).isoformat()
    groups,archive_exclusions=clean_archive(rows,cutoff)
    raw_by_id={r["match_id"]:r for r in scan["all_matches"] if isinstance(r,dict) and isinstance(r.get("match_id"),str)}
    verified_groups={}
    added=0
    for key,base in eligible["observations"].items():
        if base["market"]!="BTTS":
            continue
        if key in state["observations"]:
            excluded["already_frozen"]+=1; continue
        raw=raw_by_id[base["match_id"]]
        identity=raw.get("research_identity")
        if not identity_ok(identity):
            excluded["missing_stable_identity"]+=1; continue
        if base["match_id"] in known_ids:
            excluded["fixture_already_in_archive"]+=1; continue
        league,season,home_id,away_id=[identity[k] for k in IDENTITY]
        group_key=(league,season)
        if group_key not in verified_groups:
            prior=groups.get(group_key,[])
            league_cache=cache["leagues"].get(league)
            team_days=Counter((r["date"],t) for r in prior for t in (r["home_team_id"],r["away_team_id"]))
            if (not isinstance(league_cache,dict) or league_cache.get("league_id")!=league
                or league_cache.get("season")!=season or len(prior)<30
                or league_cache.get("matches_processed")!=len(prior)
                or any(n>1 for n in team_days.values())):
                verified_groups[group_key]=None
            else:
                hist=build_team_history(prior,{})
                verified_groups[group_key]=(prior,hist,league_cache)
        group=verified_groups[group_key]
        if group is None:
            excluded["unmatched_or_ambiguous_league_archive"]+=1; continue
        prior,hist,league_cache=group
        home,away=hist["teams"].get(home_id),hist["teams"].get(away_id)
        cached_teams=league_cache.get("teams",{})
        if not isinstance(cached_teams,dict) or not home or not away or not cached_teams.get(home_id) or not cached_teams.get(away_id):
            excluded["unmatched_team_history"]+=1; continue
        inp=btts_inputs(home,away,hist["league_average_goals_per_team_match"])
        cache_inp=btts_inputs(cached_teams[home_id],cached_teams[away_id],league_cache.get("league_average_goals_per_team_match"))
        sample=samples(home,away)
        scan_sample=raw.get("history_sample")
        scan_inputs=raw.get("scanner_inputs",{}).get("BTTS") if isinstance(raw.get("scanner_inputs"),dict) else None
        if (not inp or inp!=cache_inp or inp!=scan_inputs or not isinstance(scan_sample,dict)
            or any(scan_sample.get(k)!=v for k,v in sample.items())
            or sample!=samples(cached_teams[home_id],cached_teams[away_id])
            or btts_probability(**inp)!=base["current"]):
            excluded["historical_inputs_or_samples_disagree"]+=1; continue
        lh=sum(r["score_home"] for r in prior)/len(prior)
        la=sum(r["score_away"] for r in prior)/len(prior)
        regular=regularized_lambdas(inp,home,away,lh,la)
        # Weight as of the scheduled kickoff day (known in advance), using
        # only matches demonstrably from days preceding the original scan.
        target={"date":timestamp(base["kickoff_datetime_utc"]).astimezone(timezone.utc).date().isoformat(),
                "home_team_id":home_id,"away_team_id":away_id}
        recent=recency_lambdas(target,prior,lh,la)
        if regular is None or recent is None:
            excluded["missing_candidate_inputs"]+=1; continue
        state["observations"][key]=dict(base,research_identity=identity,archive_commit=archive_commit,
            history_generated_at=generated.isoformat(),archive_cutoff_utc=cutoff,
            archive_league_matches=len(prior),history_samples=sample,lambda_regular=list(regular),
            lambda_recent=list(recent),league_rate=100*sum(r["score_home"]>0 and r["score_away"]>0 for r in prior)/len(prior),
            smoothed_poisson=btts_probability_dc(*regular),recent_poisson=btts_probability_dc(*recent),
            dc_recent=btts_probability_dc(*recent,RHO_RECENT))
        added+=1
    validate_state(state)
    return {"new":added,"excluded":dict(excluded),"archive_exclusions":dict(archive_exclusions),
            "source_admission":base_summary}


def report(state,ledger,now,capture_summary):
    validate_state(state)
    refs=shadow.references(ledger)
    rows=list(state["observations"].values())
    decided=[];pending=[];reasons=Counter()
    for row in rows:
        result,reason=shadow.settle(row,refs,now);reasons[reason]+=1
        if result is None:pending.append(row)
        else:decided.append(dict(row,outcome=result))
    models={}
    for name in MODELS:
        m=metrics(decided,name,True)
        m["selected_total"]=sum(r[name]>=shadow.THRESHOLD for r in rows)
        m["selected_unresolved"]=sum(r[name]>=shadow.THRESHOLD for r in pending)
        models[name]=m
    return {"protocol":PROTOCOL,"updated_at":now.isoformat(),"threshold":shadow.THRESHOLD,
            "historical_report_commit":"bb34cfb2edccfe12b6d61ac5424b9d45615f39ab",
            "half_life_days":90,"rho_recent":RHO_RECENT,"capture":capture_summary,
            "market":"BTTS","captured":len(rows),"decided":len(decided),"unresolved":len(pending),
            "resolution":dict(reasons),"models":models,
            "notes":["Research only: never changes production selections.",
                     "Same verified league-season and historical scoring inputs as current scanner; all candidates on same resolved cohort.",
                     "Prior archive days strictly precede source scan UTC day; original archive revision and runner capture preserved.",
                     "No stable identity or history mismatch means no enrollment. Frozen first observation; no retrospective enrollment.",
                     "Shared provider, no independent final-score verification, no odds or profitability claims."]}


def main():
    parser=argparse.ArgumentParser()
    for arg in ("scan","ledger","archive","cache","state","report"):
        parser.add_argument("--"+arg,type=Path,required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--archive-commit",required=True)
    args=parser.parse_args()
    state,scan,ledger,archive,cache=[json.loads(p.read_text()) for p in (args.state,args.scan,args.ledger,args.archive,args.cache)]
    now=datetime.now(timezone.utc)
    summary=capture(state,scan,ledger,archive,cache,args.source_commit,args.archive_commit,now)
    result=report(state,ledger,now,summary)
    args.state.write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n")
    args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:result[k] for k in ("capture","captured","decided","unresolved")}))


if __name__=="__main__":
    main()
