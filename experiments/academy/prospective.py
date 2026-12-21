"""LDEM v2 independent prospective registry from fresh verified scanner inputs.

Use the legacy collector only in memory to reconstruct the current factual
histories. Never import any legacy observations/outcomes into v2. Freeze only
same-UTC-day fixtures with same-day historical synchronization, before kickoff.
All actual settlement comes from the existing verified official-result ledger.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse
import json

from app.prospective_audit import timestamp
from experiments.model_validation import ldem_shadow, shadow
from experiments.model_validation.ldem_research import basic_stats
from experiments.team_goal_a.backtest import Match
from .protocol import classify, claim
from .d1_scope import review_scope as d1_review_scope
from .priority_d1 import fixture_dossier
from .structural_evidence import load_registry, negative_top_evidence, fixture_hold, scope_pending

PROTOCOL="academy-ldem-prospective-v2"
START=datetime(2026,12,20,20,0,tzinfo=timezone.utc)
CONTEXT=("relative_strength","stake","favorite_scoring_capacity","outsider_offensive_behaviour","outsider_goal_distribution")


def empty_state():
    return {"protocol":PROTOCOL,"observations":{}}


def corrected(row):
    """The five factual inputs are reconstructed by the audited v1 collector.
    v2 adds the actual previous home venue; do not infer missing booleans.
    """
    check=row["checklist"]; flags=check["flags"]
    last=check["evidence"]["away_last_match"]
    if not isinstance(last,list) or len(last)!=4 or type(last[1]) is not bool:
        raise ValueError("Missing previous match venue")
    return all(v is True for v in flags.values()) and last[1] is True


def context(row,registry,now):
    if not isinstance(registry,dict) or not isinstance(registry.get("reviews"),dict):
        raise ValueError("Invalid v2 review registry")
    review=registry["reviews"].get(row["match_id"])
    if not isinstance(review,dict):return None
    reviewed=timestamp(review.get("reviewed_at"));kick=timestamp(row["kickoff_datetime_utc"])
    if (not reviewed or not kick or not reviewed<=now<kick-timedelta(minutes=10)
        or review.get("match_id")!=row["match_id"]
        or review.get("research_identity")!=row["research_identity"]
        or timestamp(review.get("kickoff_datetime_utc"))!=kick
        or not isinstance(review.get("seasonal"),list) or not isinstance(review.get("claims"),list)):
        return None
    idn=row["research_identity"]
    try:year=int(idn["season"].split("/")[0])
    except (ValueError,TypeError,KeyError):return None
    fixture=Match(kick.date().isoformat(),idn["home_team_id"],idn["away_team_id"],(0,0),None)
    level=classify(review["seasonal"],fixture.away,idn["league_id"],year,fixture.day)
    if level not in ("TOP1","TOP2"):return None
    for criterion in CONTEXT:
        team=fixture.home if criterion.startswith("outsider_") else fixture.away
        if claim(review["claims"],fixture,idn["league_id"],team,criterion) is not True:
            return None
    # Context is an evidence-format validation and reviewer assertion, not
    # independent verification of the factual claims or URLs.
    return {"admitted_at":now.isoformat(),"favorite_level":level,"review":review}


def validate(state):
    if not isinstance(state,dict) or state.get("protocol")!=PROTOCOL or not isinstance(state.get("observations"),dict):
        raise ValueError("Invalid Academy v2 state; never reset existing data")
    # Validate canonical v1 source fields (the v1 context is always None).
    originals={k:v["source"] for k,v in state["observations"].items()}
    ldem_shadow.validate_state({"protocol":ldem_shadow.PROTOCOL,"observations":originals})
    for key,v in state["observations"].items():
        row=v["source"]; captured=timestamp(row["captured_at"]);kick=timestamp(row["kickoff_datetime_utc"])
        generated=timestamp(row.get("history_generated_at"))
        if (captured<START or not generated or generated.date()!=captured.date()
            or captured.date()!=kick.date() or row.get("context") is not None
            or v.get("factual_pass") is not corrected(row)):
            raise ValueError("Invalid Academy v2 frozen input")
        c=v.get("context")
        if c is not None:
            admitted=timestamp(c.get("admitted_at"))
            if not admitted or admitted<captured or not v["factual_pass"] or context(row,{"reviews":{row["match_id"]:c["review"]}},admitted)!=c:
                raise ValueError("Invalid Academy v2 contextual admission")


def capture(state,scan,ledger,archive,cache,reviews,source_commit,archive_commit,now):
    validate(state)
    if not isinstance(reviews,dict) or not isinstance(reviews.get("reviews"),dict):
        raise ValueError("Invalid Academy review registry")
    if now<START:return {"new":0,"new_context":0,"reason":"before_start"}
    fresh=ldem_shadow.empty_state()
    source=ldem_shadow.capture(fresh,scan,ledger,archive,cache,{"reviews":{}},source_commit,archive_commit,now)
    excluded=Counter();new=contexts=0
    registry=load_registry(); queue=[]; contradictions=[]; holds=[]; scope=[]
    for key,row in fresh["observations"].items():
        kick=timestamp(row["kickoff_datetime_utc"]);generated=timestamp(row["history_generated_at"])
        facts=corrected(row)
        # A rolling worklist, not a frozen cohort. Upcoming results may change
        # its checklist. Use only a fresh verified reconstruction and today's
        # history, never import prior queue entries or stale history.
        negative=negative_top_evidence(row['research_identity'],registry,now.date().isoformat())
        hold=fixture_hold(row,registry,now)
        pending_scope=scope_pending(row['research_identity'])
        d1_scope=d1_review_scope(row['research_identity'],now.date().isoformat())
        if facts and generated.date()==now.date() and now<kick<now+timedelta(days=7):
            dossier={k:row[k] for k in ('match_id','league','home_team','away_team','kickoff_datetime_utc',
                'research_identity','history_generated_at','archive_cutoff_utc','source_commit','archive_commit')}
            dossier.update(evidence=row['checklist']['evidence'],status='needs_context_and_recheck',
                missing=['TOP1/2 sur cinq saisons',*CONTEXT],
                source_observed_at=row['observed_at'])
            if d1_scope:
                dossier.update(d1_documentary_scope=d1_scope)
                detail=fixture_dossier(row["research_identity"],now.date().isoformat(),"ldem")
                if detail is not None:dossier["priority_structural_dossier"]=detail
            if hold:
                dossier.update(status='official_fixture_hold',fixture_evidence=hold,structural_evidence=negative)
                holds.append(dossier)
            elif negative:
                dossier.update(status='documented_non_top12',structural_evidence=negative)
                contradictions.append(dossier)
            elif pending_scope:
                dossier.update(status='division_protocol_pending',scope_evidence=pending_scope)
                scope.append(dossier)
            elif d1_scope and d1_scope['status']!='documentary_only':
                dossier.update(status='unverified_identity');scope.append(dossier)
            else:
                if d1_scope:dossier.update(status='documentary_only_pending_top_dossier')
                queue.append(dossier)
        if hold:
            excluded['official_fixture_hold']+=1;continue
        if kick.date()!=now.date() or generated.date()!=now.date():
            excluded["not_same_utc_day_or_history_not_today"]+=1;continue
        if key not in state["observations"]:
            state["observations"][key]={"source":row,"factual_pass":facts,"context":None}
            new+=1
        stored=state["observations"][key]; original=stored["source"]
        # A late review may be admitted only against a fresh unchanged input.
        if (not negative and not pending_scope and not d1_scope and stored["context"] is None and stored["factual_pass"] and facts
            and all(original[k]==row[k] for k in ("research_identity","kickoff_datetime_utc","checklist"))):
            admitted=context(row,reviews,now)
            if admitted:
                stored["context"]=admitted;contexts+=1
    validate(state)
    return {"new":new,"new_context":contexts,"excluded":dict(excluded),"source":source,
            "review_queue":{"rows":sorted([r for r in queue if not any(v["context"] is not None
                and v["source"]["match_id"]==r["match_id"] for v in state["observations"].values())],key=lambda r:r['kickoff_datetime_utc']),
            "documented_exclusions":sorted(contradictions,key=lambda r:r['kickoff_datetime_utc']),
            "fixture_holds":sorted(holds,key=lambda r:r['kickoff_datetime_utc']),
            "division_pending":sorted(scope,key=lambda r:r['kickoff_datetime_utc']),
            "status":"fresh" if fresh['observations'] and any(timestamp(r['history_generated_at']).date()==now.date()
                for r in fresh['observations'].values()) else "unavailable", "horizon_days":7,
                "scan_generated_at":scan.get("generated_at"),"history_generated_at":scan.get("history_generated_at")}}


def report(state,ledger,now,capture_summary):
    validate(state)
    refs=shadow.references(ledger)
    rows=[]
    for v in state["observations"].values():
        r=v["source"]
        outcome,reason=shadow.settle(r,refs,now)
        rows.append(dict(match_id=r["match_id"],league=r["league"],home_team=r["home_team"],away_team=r["away_team"],
            kickoff_datetime_utc=r["kickoff_datetime_utc"],captured_at=r["captured_at"],factual_pass=v["factual_pass"],
            strict_reviewed=v["context"] is not None,outcome=outcome,resolution=reason,
            evidence=r["checklist"]["evidence"]))
    def stats(predicate):
        subset=[r for r in rows if predicate(r)]
        return dict(basic_stats([r for r in subset if r["outcome"] is not None]),
                    total=len(subset),pending=sum(r["outcome"] is None for r in subset))
    return dict(protocol=PROTOCOL,updated_at=now.isoformat(),capture={k:v for k,v in capture_summary.items() if k!="review_queue"},
                review_queue=capture_summary.get("review_queue",{"status":"unavailable","rows":[],"documented_exclusions":[]}),
                total_observations=len(rows),baseline=stats(lambda r:True),
                factual=stats(lambda r:r["factual_pass"]),strict=stats(lambda r:r["strict_reviewed"]),
                # All rows are measurements, not official production selections.
                rows=sorted([r for r in rows if r["factual_pass"]],key=lambda r:r["kickoff_datetime_utc"]),
                notes=["Same-UTC-day input freezes only; no v1 enrollment or backfill.",
                       "Strict context relies on prior dated evidence and review; no automatic truth.",
                       "Result ledger is not independent external corroboration; no ROI or production selections."])


def main():
    p=argparse.ArgumentParser()
    for arg in ("scan","ledger","archive","cache","state","reviews","report"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--source-commit",required=True);p.add_argument("--archive-commit",required=True)
    a=p.parse_args()
    state,scan,ledger,archive,cache,reviews=[json.loads(path.read_text()) for path in
        (a.state,a.scan,a.ledger,a.archive,a.cache,a.reviews)]
    now=datetime.now(timezone.utc)
    summary=capture(state,scan,ledger,archive,cache,reviews,a.source_commit,a.archive_commit,now)
    result=report(state,ledger,now,summary)
    a.state.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n")
    a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("total_observations","factual","strict")}))
if __name__=="__main__":main()

