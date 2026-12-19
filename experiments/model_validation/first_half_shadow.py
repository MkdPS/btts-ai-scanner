"""Prospective first-half comparison; independent research, no production picks."""
import argparse
import json
from collections import Counter
from datetime import datetime,timedelta,timezone
from pathlib import Path

from app.first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from app.historical_stats import build_team_history, first_half_inputs
from app.prospective_audit import timestamp
from experiments.model_validation.chronological import clean_archive,metrics
from experiments.model_validation.first_half_research import (
    FEATURES,predict_logistic,venue_features,verified_flags,
)
from experiments.model_validation.pilot import first_half_candidate
from experiments.model_validation.recency_shadow import identity_ok,samples,MAX_HISTORY_AGE
from experiments.model_validation import shadow

PROTOCOL="first-half-shadow-v1"
START=datetime(2026,12,19,21,49,tzinfo=timezone.utc)
# Frozen after the matched 3,050-training-target chronological fit.
PARAMS=(0.5609862837920186,0.31694101859244916,-0.03755649729273278,
        0.020416076687050845,0.09839195388187091,0.10111901786608296,0.10257775890218962)
MODELS=("current","league_rate","venue_market_rate","calibrated_current","recent_venue_rate",
        "last5_smoothed","venue_min","concordant_recent","poisson_goals","logistic_combination")
SCORES={"current","venue_min","concordant_recent"}


def empty_state():
    return {"protocol":PROTOCOL,"observations":{}}


def validate_state(state):
    if not isinstance(state,dict) or state.get("protocol")!=PROTOCOL:
        raise ValueError("Invalid first-half shadow state")
    shadow.validate_state({"protocol":shadow.PROTOCOL,"observations":state.get("observations")})
    for r in state["observations"].values():
        recorded=timestamp(r["captured_at"])
        historical=timestamp(r.get("history_generated_at"))
        if (r["market"]!="First Half Goal" or recorded<START or not historical
            or historical>timestamp(r["scan_generated_at"])
            or recorded-historical>MAX_HISTORY_AGE or not identity_ok(r.get("research_identity"))
            or not shadow.valid_source_commit(r.get("archive_commit"))
            or not all(shadow.finite_score(r.get(k)) for k in MODELS)
            or r["logistic_combination"]!=predict_logistic(r,PARAMS)):
            raise ValueError("Invalid frozen first-half score, identity or date")


def capture(state,scan,ledger,archive,cache,events,source_commit,archive_commit,now):
    validate_state(state)
    if now.tzinfo is None or now<START or not shadow.valid_source_commit(archive_commit):
        raise ValueError("Invalid first-half shadow clock or archive commit")
    if not isinstance(events,dict) or not isinstance(archive,(dict,list)):
        raise ValueError("Missing or invalid event archive")
    eligible=shadow.empty_state()
    base_summary=shadow.capture(eligible,scan,ledger,source_commit,now)
    excluded=Counter()
    scanned=timestamp(scan.get("scan_started_at"))
    generated=timestamp(scan.get("history_generated_at"))
    if (not isinstance(cache,dict) or not isinstance(cache.get("leagues"),dict)
        or not scanned or not generated or timestamp(cache.get("generated_at"))!=generated
        or generated>scanned or now-generated>MAX_HISTORY_AGE):
        return {"new":0,"excluded":{"history_revision_mismatch_or_stale":1},"source_admission":base_summary}
    rows=list(archive.values()) if isinstance(archive,dict) else archive
    known_ids={r.get("id") for r in rows if isinstance(r,dict) and isinstance(r.get("id"),str)}
    cutoff=(scanned.astimezone(timezone.utc).date()-timedelta(days=1)).isoformat()
    groups,archive_exclusions=clean_archive(rows,cutoff)
    raw_by_id={r["match_id"]:r for r in scan["all_matches"] if isinstance(r,dict) and isinstance(r.get("match_id"),str)}
    checked={}
    added=0
    for key,base in eligible["observations"].items():
        if base["market"]!="First Half Goal":continue
        if key in state["observations"]:
            excluded["already_frozen"]+=1;continue
        raw=raw_by_id[base["match_id"]]
        identity=raw.get("research_identity")
        if not identity_ok(identity):
            excluded["missing_stable_identity"]+=1;continue
        if base["match_id"] in known_ids:
            excluded["fixture_already_in_archive"]+=1;continue
        league,season,home_id,away_id=[identity[k] for k in ("league_id","season","home_team_id","away_team_id")]
        group_key=(league,season)
        if group_key not in checked:
            prior=groups.get(group_key,[])
            league_cache=cache["leagues"].get(league)
            team_days=Counter((r["date"],t) for r in prior for t in (r["home_team_id"],r["away_team_id"]))
            checked[group_key]=None
            if (isinstance(league_cache,dict) and league_cache.get("league_id")==league
                and league_cache.get("season")==season and len(prior)>=30
                and league_cache.get("matches_processed")==len(prior)
                and league_cache.get("events_complete") is True
                and league_cache.get("event_matches_verified")==len(prior)
                and not any(n>1 for n in team_days.values())):
                verified,flags,counts=verified_flags(prior,events)
                # The research event validator is stricter than production's
                # minimum reconciliation; reject the whole league if any list
                # is incomplete, attribution ambiguous, or minute invalid.
                if len(verified)==len(prior):
                    checked[group_key]=(prior,flags,counts,build_team_history(prior,verified),league_cache)
        group=checked[group_key]
        if group is None:
            excluded["unmatched_or_incomplete_league_event_archive"]+=1;continue
        prior,flags,counts,hist,league_cache=group
        home,away=hist["teams"].get(home_id),hist["teams"].get(away_id)
        cached=league_cache.get("teams",{})
        if not isinstance(cached,dict) or not home or not away or not cached.get(home_id) or not cached.get(away_id):
            excluded["unmatched_team_history"]+=1;continue
        pair=first_half_inputs(home,away)
        cache_pair=first_half_inputs(cached[home_id],cached[away_id])
        sample=samples(home,away)
        scan_sample=raw.get("history_sample")
        scan_pair=raw.get("scanner_inputs",{}).get("First Half Goal") if isinstance(raw.get("scanner_inputs"),dict) else None
        if (not pair or pair!=cache_pair or scan_pair!={"home":pair[0],"away":pair[1]}
            or not isinstance(scan_sample,dict) or scan_sample.get("event_history_complete") is not True
            or any(scan_sample.get(k)!=v for k,v in sample.items())
            or sample!=samples(cached[home_id],cached[away_id])
            or calculate_first_half_score(FirstHalfTeamStats(**pair[0]),FirstHalfTeamStats(**pair[1]))["score"]!=base["current"]):
            excluded["historical_inputs_or_samples_disagree"]+=1;continue
        base_rate=sum(flags.values())/len(flags)
        target={"date":timestamp(base["kickoff_datetime_utc"]).astimezone(timezone.utc).date().isoformat(),
                "home_team_id":home_id,"away_team_id":away_id}
        direct=first_half_candidate(target,prior,flags)
        extra=venue_features(target,prior,flags,counts,base_rate,pair)
        if direct is None or extra is None:
            excluded["missing_candidate_inputs"]+=1;continue
        frozen=dict(base,**extra,research_identity=identity,archive_commit=archive_commit,
                    history_generated_at=generated.isoformat(),archive_cutoff_utc=cutoff,
                    archive_league_matches=len(prior),verified_events=len(flags),history_samples=sample,
                    league_rate=100*base_rate,venue_market_rate=direct)
        frozen["logistic_combination"]=predict_logistic(frozen,PARAMS)
        state["observations"][key]=frozen
        added+=1
    validate_state(state)
    return {"new":added,"excluded":dict(excluded),"archive_exclusions":dict(archive_exclusions),
            "source_admission":base_summary}


def report(state,ledger,now,capture_summary):
    validate_state(state)
    refs=shadow.references(ledger)
    rows=list(state["observations"].values())
    decided=[];pending=[];reasons=Counter()
    for r in rows:
        result,reason=shadow.settle(r,refs,now);reasons[reason]+=1
        if result is None:pending.append(r)
        else:decided.append(dict(r,outcome=result))
    models={}
    for name in MODELS:
        m=metrics(decided,name,name not in SCORES)
        m["selected_total"]=sum(r[name]>=shadow.THRESHOLD for r in rows)
        m["selected_unresolved"]=sum(r[name]>=shadow.THRESHOLD for r in pending)
        models[name]=m
    return {"protocol":PROTOCOL,"updated_at":now.isoformat(),"threshold":shadow.THRESHOLD,
            "market":"First Half Goal","training_cutoff":"2026-10-31","logistic_parameters":PARAMS,
            "capture":capture_summary,"captured":len(rows),"decided":len(decided),"unresolved":len(pending),
            "resolution":dict(reasons),"models":models,
            "notes":["Research only, all alternatives use the identical verified settled cohort.",
                     "Whole first-half goal target, including 45+ stoppage time; no missing events treated as zero.",
                     "Frozen pre-match capture with matching league-season, archive/cache revision and exact current score inputs.",
                     "Prior archive days before source scan UTC day; no inference from names or final results.",
                     "No odds, independently corroborated outcomes or profitability claim; never automatic promotion."]}


def main():
    parser=argparse.ArgumentParser()
    for arg in ("scan","ledger","archive","cache","events","state","report"):
        parser.add_argument("--"+arg,type=Path,required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--archive-commit",required=True)
    args=parser.parse_args()
    state,scan,ledger,archive,cache,events=[json.loads(p.read_text()) for p in (args.state,args.scan,args.ledger,args.archive,args.cache,args.events)]
    now=datetime.now(timezone.utc)
    summary=capture(state,scan,ledger,archive,cache,events,args.source_commit,args.archive_commit,now)
    result=report(state,ledger,now,summary)
    args.state.write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n")
    args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:result[k] for k in ("capture","captured","decided","unresolved")}))


if __name__=="__main__":
    main()
