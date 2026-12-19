"""Frozen experimental prematch cohort, independent from production decisions."""
import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path

from app.prospective_audit import timestamp, _facts, _outcome
from experiments.model_validation.chronological import calibrated, metrics

PROTOCOL = "calibration-shadow-v1"
THRESHOLD = 75
# Fixed at 19 Dec 2026 after the chronological evaluation. No refitting.
CONFIG = {
    "BTTS": ("btts-poisson-venue-v1", (0.39879814025938226, 0.24162176392073892)),
    "First Half Goal": ("first-half-weighted-v1", (0.9593226330413881, 0.4932249506962194)),
}
MAX_SCAN_AGE = timedelta(minutes=45)
MIN_LEAD = timedelta(minutes=10)
START = datetime(2026, 12, 19, 21, 30, tzinfo=timezone.utc)
MODELS = ("current", "calibrated_current")


def empty_state():
    return {"protocol": PROTOCOL, "observations": {}}


def state_key(match_id, market):
    return json.dumps([match_id, market], separators=(",", ":"))


def finite_score(score):
    return type(score) in (float, int) and isfinite(score) and 0 <= score <= 100


def valid_source_commit(commit):
    return isinstance(commit, str) and re.fullmatch(r"[a-f0-9]{40}", commit) is not None


def validate_state(state):
    """Fail closed on corrupt or changed experiment state, never reset it."""
    if not isinstance(state, dict) or state.get("protocol") != PROTOCOL or not isinstance(state.get("observations"), dict):
        raise ValueError("Invalid shadow state or protocol; do not overwrite")
    for key, row in state["observations"].items():
        if not isinstance(row, dict):
            raise ValueError("Invalid frozen observation")
        market, match_id = row.get("market"), row.get("match_id")
        if market not in CONFIG or not isinstance(match_id, str) or not match_id or key != state_key(match_id, market):
            raise ValueError("Invalid frozen identity")
        kick, recorded, observed, generated = [timestamp(row.get(k)) for k in
            ("kickoff_datetime_utc", "captured_at", "observed_at", "scan_generated_at")]
        current, candidate = row.get("current"), row.get("calibrated_current")
        version, params = CONFIG[market]
        if (row.get("model_version") != version or not valid_source_commit(row.get("source_commit"))
            or not all((kick, recorded, observed, generated)) or observed > generated or generated > recorded
            or recorded < START or recorded-generated > MAX_SCAN_AGE or kick-recorded < MIN_LEAD
            or not finite_score(current) or not finite_score(candidate)
            or candidate != calibrated(current, params)):
            raise ValueError("Invalid frozen time, version, or score")


def references(ledger):
    if not isinstance(ledger, dict) or any(not isinstance(ledger.get(k), list) for k in ("evaluations","selections")):
        raise ValueError("Performance journal missing or malformed")
    refs = defaultdict(list)
    for field in ("evaluations", "selections"):
        for row in ledger[field]:
            if isinstance(row, dict) and isinstance(row.get("match_id"),str) and row.get("scanner") in CONFIG:
                refs[(row["match_id"], row["scanner"])].append(row)
    return refs


def capture(state, scan, ledger, source_commit, now):
    validate_state(state)
    if not valid_source_commit(source_commit) or now.tzinfo is None or now < START:
        raise ValueError("Invalid source revision or experiment clock")
    refs = references(ledger)
    excluded = Counter()
    if not isinstance(scan, dict) or scan.get("status") != "ok" or not isinstance(scan.get("all_matches"),list):
        raise ValueError("Missing or invalid production snapshot")
    generated, started = timestamp(scan.get("generated_at")), timestamp(scan.get("scan_started_at"))
    if not generated or not started or started > generated or generated > now or now-generated>MAX_SCAN_AGE:
        return {"new":0,"excluded":{"stale_or_invalid_scan":1}}
    rows = scan["all_matches"]
    counts = Counter(r.get("match_id") for r in rows if isinstance(r,dict) and isinstance(r.get("match_id"),str))
    new = 0
    for match in rows:
        if not isinstance(match,dict):
            excluded["invalid_match"]+=1; continue
        ident, kickoff = match.get("match_id"), timestamp(match.get("kickoff_datetime_utc"))
        if not isinstance(ident,str) or not ident or counts[ident]!=1:
            excluded["ambiguous_match_identity"]+=1; continue
        if not kickoff or match.get("date_missing_from_provider") is not False or match.get("status")!="not_started" or kickoff-now<MIN_LEAD:
            excluded["not_verified_prematch_or_too_late"]+=1; continue
        scanners = match.get("scanners")
        if not isinstance(scanners,dict):
            excluded["invalid_scanners"]+=1; continue
        for market,(version,params) in CONFIG.items():
            raw=scanners.get(market)
            if raw is None:
                continue
            key = state_key(ident,market)
            if key in state["observations"]:
                excluded["already_frozen"]+=1; continue
            if not isinstance(raw,dict):
                excluded["invalid_score"]+=1; continue
            score, observed = raw.get("score"), timestamp(raw.get("observed_at"))
            if (raw.get("model_version")!=version or raw.get("threshold")!=THRESHOLD
                or not finite_score(score) or raw.get("selected") is not (score>=THRESHOLD)
                or not observed or not started<=observed<=generated):
                excluded["invalid_score_version_or_time"]+=1; continue
            related = refs[(ident,market)]
            # Exclude already-settled or inconsistently scheduled journal entries.
            if any(r.get("status") in ("settled","won","lost") or
                   (timestamp(r.get("kickoff_datetime_utc")) not in (None,kickoff))
                   for r in related):
                excluded["already_settled_or_kickoff_conflict"]+=1; continue
            state["observations"][key] = {
                "match_id":ident,"market":market,"model_version":version,
                "league":match.get("league"),"home_team":match.get("home_team"),"away_team":match.get("away_team"),
                "kickoff_datetime_utc":kickoff.isoformat(),"observed_at":observed.isoformat(),
                "scan_generated_at":generated.isoformat(),"captured_at":now.isoformat(),
                "source_commit":source_commit,"current":score,"calibrated_current":calibrated(score,params),
            }
            new+=1
    validate_state(state)
    return {"new":new,"excluded":dict(excluded)}


def settle(row, refs, now):
    kickoff=timestamp(row["kickoff_datetime_utc"])
    captured=timestamp(row["captured_at"])
    market=row["market"]
    related=refs[(row["match_id"],market)]
    if not related or now<kickoff:
        return None,"awaiting_result"
    if any(timestamp(r.get("kickoff_datetime_utc")) not in (None,kickoff) for r in related):
        return None,"kickoff_conflict"
    # Same stable match identity, explicit matching kickoff and verified final facts.
    candidates=[f for r in related if timestamp(r.get("kickoff_datetime_utc"))==kickoff
                and (f:=_facts(r,market)) is not None and max(kickoff,captured)<f[2]<=now]
    facts={(r[0],r[1]) for r in candidates}
    if not facts:
        return None,"awaiting_verified_result"
    if len(facts)!=1:
        return None,"conflicting_final_facts"
    final,times=next(iter(facts))
    return _outcome({"scanner":market},final,times),"settled"


def report(state, ledger, now, capture_summary):
    validate_state(state)
    refs=references(ledger)
    markets={}
    for market in CONFIG:
        rows=[r for r in state["observations"].values() if r["market"]==market]
        decided=[]; pending=[]; reasons=Counter()
        for row in rows:
            outcome,reason=settle(row,refs,now)
            reasons[reason]+=1
            if outcome is None:
                pending.append(row)
            else:
                decided.append(dict(row,outcome=outcome))
        models={}
        for model in MODELS:
            m=metrics(decided,model,model!="current" or market=="BTTS")
            m["selected_total"]=sum(r[model]>=THRESHOLD for r in rows)
            m["selected_unresolved"]=sum(r[model]>=THRESHOLD for r in pending)
            models[model]=m
        markets[market]={"captured":len(rows),"decided":len(decided),"unresolved":len(pending),
            "resolution":dict(reasons),"models":models}
    return {"protocol":PROTOCOL,"updated_at":now.isoformat(),"threshold":THRESHOLD,
            "training_cutoff":"2026-10-31","historical_report_commit":"fd70466623e3e83c4a7dd829ae3cc23687598254",
            "capture":capture_summary,"markets":markets,
            "late_goal":"Not enrolled: needs distinct timestamped live state and outcomes.",
            "notes":["Research only; frozen first observation per match and market, never a production decision.",
                "Capture time recorded by the automation, not a separately verified publication time. Minimum lead 10 min.",
                "Identical resolved observations for both models; unresolved excluded from rates.",
                "Production snapshot does not contain stable league IDs; domestic-only scope cannot be certified here.",
                "No odds or independently corroborated final scores; no profitability or promotion claim."]}


def main():
    parser=argparse.ArgumentParser()
    for arg in ("scan","ledger","state","report"):
        parser.add_argument("--"+arg,type=Path,required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    state=json.loads(args.state.read_text())
    scan=json.loads(args.scan.read_text())
    ledger=json.loads(args.ledger.read_text())
    now=datetime.now(timezone.utc)
    summary=capture(state,scan,ledger,args.source_commit,now)
    result=report(state,ledger,now,summary)
    # Write only after successful validation of both inputs and outputs.
    args.state.write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n")
    args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"capture":summary,"markets":{k:{x:m[x] for x in ("captured","decided","unresolved")} for k,m in result["markets"].items()}}))


if __name__=="__main__":
    main()
