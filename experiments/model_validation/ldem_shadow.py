"""Independent prospective LDEM research, read-only production inputs."""
import argparse
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.engine import btts_probability
from app.historical_stats import build_team_history,btts_inputs
from app.prospective_audit import timestamp
from experiments.model_validation.chronological import clean_archive
from experiments.model_validation import shadow, recency_shadow
from experiments.model_validation.ldem_research import VERSION, FACTS, THRESHOLD, factual_checklist, review_context, basic_stats

PROTOCOL="ldem-prospective-v1"
START=datetime(2026,12,19,22,19,tzinfo=timezone.utc)

def empty_state():return {"protocol":PROTOCOL,"observations":{}}

def validate_state(state):
    if not isinstance(state,dict) or state.get("protocol")!=PROTOCOL:
        raise ValueError("Invalid LDEM state; refuse to overwrite")
    shadow.validate_state({"protocol":shadow.PROTOCOL,"observations":state.get("observations")})
    for row in state["observations"].values():
        flags=(row.get("checklist") or {}).get("flags")
        captured=timestamp(row["captured_at"])
        if (row["market"]!="BTTS" or captured<START or not recency_shadow.identity_ok(row.get("research_identity"))
            or not shadow.valid_source_commit(row.get("archive_commit"))
            or not isinstance(flags,dict) or set(flags)!=set(FACTS) or any(type(v) is not bool for v in flags.values())
            or row["checklist"].get("passes") is not all(flags.values())):
            raise ValueError("Invalid LDEM observation")
        c=row.get("context")
        if c is not None:
            checked=timestamp(c.get("admitted_at"))
            if not checked or not row["checklist"]["passes"]:raise ValueError("Invalid contextual admission")
            review={"match_id":row["match_id"],"research_identity":row["research_identity"],
                    "kickoff_datetime_utc":row["kickoff_datetime_utc"],"reviewed_at":c.get("reviewed_at"),
                    "reviewer":c.get("reviewer"),"claims":c.get("claims")}
            if review_context(row,review,checked)!=c:raise ValueError("Context was modified or invalid")


def capture(state,scan,ledger,archive,cache,reviews,source_commit,archive_commit,now):
    validate_state(state)
    if now.tzinfo is None or now<START or not shadow.valid_source_commit(archive_commit):
        raise ValueError("Invalid experiment clock or archive commit")
    if not isinstance(reviews,dict) or not isinstance(reviews.get("reviews"),dict):
        raise ValueError("Invalid review registry")
    eligible=shadow.empty_state()
    basic=shadow.capture(eligible,scan,ledger,source_commit,now)
    excluded=Counter()
    scanned=timestamp(scan.get("scan_started_at"));generated=timestamp(scan.get("history_generated_at"))
    if (not isinstance(cache,dict) or not isinstance(cache.get("leagues"),dict)
        or not scanned or not generated or timestamp(cache.get("generated_at"))!=generated
        or generated>scanned or now-generated>recency_shadow.MAX_HISTORY_AGE):
        return {"new":0,"new_context":0,"excluded":{"history_revision_mismatch_or_stale":1},"source_admission":basic}
    if not isinstance(archive,(list,dict)):raise ValueError("Invalid archive")
    rows=list(archive.values()) if isinstance(archive,dict) else archive
    ids={r.get("id") for r in rows if isinstance(r,dict)}
    cutoff=(scanned.date()-timedelta(days=1)).isoformat()
    groups,archive_excluded=clean_archive(rows,cutoff)
    raw_by_id={r["match_id"]:r for r in scan["all_matches"] if isinstance(r,dict) and isinstance(r.get("match_id"),str)}
    verified={}
    added=contexts=0
    for key,base in eligible["observations"].items():
        if base["market"]!="BTTS":continue
        raw=raw_by_id[base["match_id"]];identity=raw.get("research_identity")
        if not recency_shadow.identity_ok(identity) or base["match_id"] in ids:
            excluded["unstable_identity_or_already_completed"]+=1;continue
        league,season,hid,aid=[identity[k] for k in recency_shadow.IDENTITY]
        group=(league,season)
        if group not in verified:
            prior=groups.get(group,[]); lc=cache["leagues"].get(league)
            counts=Counter((r["date"],t) for r in prior for t in (r["home_team_id"],r["away_team_id"]))
            if (not isinstance(lc,dict) or lc.get("league_id")!=league or lc.get("season")!=season
                or len(prior)<30 or lc.get("matches_processed")!=len(prior) or any(n>1 for n in counts.values())):
                verified[group]=None
            else: verified[group]=(prior,build_team_history(prior,{}),lc)
        group_data=verified[group]
        if group_data is None:excluded["archive_mismatch_or_ambiguous_league"]+=1;continue
        prior,hist,lc=group_data;teams=hist["teams"]; cached=lc.get("teams") or {}
        h,a=teams.get(hid),teams.get(aid)
        if not h or not a or not cached.get(hid) or not cached.get(aid):
            excluded["missing_team"]+=1;continue
        inp=btts_inputs(h,a,hist["league_average_goals_per_team_match"])
        ci=btts_inputs(cached[hid],cached[aid],lc.get("league_average_goals_per_team_match"))
        sample=recency_shadow.samples(h,a);ss=raw.get("history_sample")
        if (not inp or inp!=ci or inp!=raw.get("scanner_inputs",{}).get("BTTS")
            or not isinstance(ss,dict) or any(ss.get(k)!=v for k,v in sample.items())
            or sample!=recency_shadow.samples(cached[hid],cached[aid]) or btts_probability(**inp)!=base["current"]):
            excluded["inputs_or_samples_disagree"]+=1;continue
        facts=factual_checklist(prior,hid,aid,scanned.date().isoformat())
        if facts is None:excluded["insufficient_checklist_history"]+=1;continue
        if key not in state["observations"]:
            state["observations"][key]=dict(base,research_identity=identity,archive_commit=archive_commit,
                history_generated_at=generated.isoformat(),archive_cutoff_utc=cutoff,checklist=facts,context=None)
            added+=1
        row=state["observations"][key]
        # Never backdate a review or apply it to a changed fixture/history.
        if (row["context"] is None and facts["passes"] and row["checklist"]==facts
            and row["research_identity"]==identity and row["current"]==base["current"]
            and row["kickoff_datetime_utc"]==base["kickoff_datetime_utc"]):
            accepted=review_context(row,reviews["reviews"].get(row["match_id"]),now)
            if accepted:row["context"]=accepted;contexts+=1
    validate_state(state)
    return {"new":added,"new_context":contexts,"excluded":dict(excluded),"archive_exclusions":dict(archive_excluded),"source_admission":basic}


def report(state,ledger,now,capture_summary):
    validate_state(state)
    refs=shadow.references(ledger);rows=list(state["observations"].values());decided=[];pending=[];reasons=Counter()
    for r in rows:
        result,reason=shadow.settle(r,refs,now);reasons[reason]+=1
        if result is None:pending.append(r)
        else:decided.append(dict(r,outcome=result))
    predicates={"poisson":lambda r:r["current"]>=THRESHOLD,
        "observable_checklist_only":lambda r:r["checklist"]["passes"],
        "poisson_and_observable_checklist":lambda r:r["current"]>=THRESHOLD and r["checklist"]["passes"],
        "strict_ldem_reviewed":lambda r:r["checklist"]["passes"] and r["context"] is not None,
        "strict_combined_reviewed":lambda r:r["current"]>=THRESHOLD and r["checklist"]["passes"] and r["context"] is not None}
    models={}
    for name,predicate in predicates.items():
        models[name]=dict(basic_stats([r for r in decided if predicate(r)]),
            total_signals=sum(predicate(r) for r in rows),pending=sum(predicate(r) for r in pending))
    directions={}
    for direction in ("defend","gain"):
        subset=[r for r in decided if r["context"] and r["context"]["direction"]==direction]
        directions[direction]={"ldem":basic_stats(subset),"combined":basic_stats([r for r in subset if r["current"]>=THRESHOLD])}
    waiting=[r for r in rows if r["checklist"]["passes"] and r["context"] is None]
    return {"protocol":PROTOCOL,"updated_at":now.isoformat(),"threshold":THRESHOLD,"capture":capture_summary,
        "captured":len(rows),"decided":len(decided),"unresolved":len(pending),"resolution":dict(reasons),
        "context_missing":len(waiting),"fully_documented_reviews":sum(r["context"] is not None for r in rows),
        "models":models,"directions":directions,
        "upcoming_to_document":[{"match_id":r["match_id"],"home_team":r["home_team"],"away_team":r["away_team"],
           "league":r["league"],"kickoff_datetime_utc":r["kickoff_datetime_utc"],"poisson":r["current"],
           "research_identity":r["research_identity"],"evidence":r["checklist"]["evidence"]}
           for r in sorted(waiting,key=lambda r:r["kickoff_datetime_utc"]) if timestamp(r["kickoff_datetime_utc"])>now],
        "notes":["Strict LDEM and combined require all factual and contextual criteria, not merely a partial checklist.",
                 "Both defending and gaining an important place admitted by explicit pre-kickoff review.",
                 "Manual review gate checks provenance and structure, not truth of cited claims; no automatic context approval.",
                 "All prospective observations frozen from verified current scanner + archive; no production promotion or odds."]}


def main():
    parser=argparse.ArgumentParser()
    for arg in ("scan","ledger","archive","cache","state","reviews","report"):
        parser.add_argument("--"+arg,type=Path,required=True)
    parser.add_argument("--source-commit",required=True);parser.add_argument("--archive-commit",required=True)
    args=parser.parse_args()
    state,scan,ledger,archive,cache,reviews=[json.loads(p.read_text()) for p in (args.state,args.scan,args.ledger,args.archive,args.cache,args.reviews)]
    now=datetime.now(timezone.utc)
    summary=capture(state,scan,ledger,archive,cache,reviews,args.source_commit,args.archive_commit,now)
    result=report(state,ledger,now,summary)
    args.state.write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n")
    args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:result[k] for k in ("capture","captured","decided","unresolved","context_missing","fully_documented_reviews")}))

if __name__=="__main__":main()
