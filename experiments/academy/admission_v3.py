"""Prospective V3 admission, independent from V2 and optional indicators.

Context reviews must be sourced, exact, and frozen before kickoff. Unknown never
passes; an ordinary documented opponent is not a classified TOP or a proof of
relative strength. No historical reconstruction of selections.
"""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import Counter
from app.prospective_audit import timestamp
from experiments.team_goal_a.backtest import Match
from .protocol import evidence_ok, claim
from .protocol_v3 import TOP_CONTEXT, LDEM_CONTEXT, stake, outcome, ldem_gain_allowed
from .context_v3 import disparity, official_context, verified_fixture
from .qualitative_context_v3 import evaluate as evaluate_qualitative
from . import automation_status_v3

PROTOCOL="academy-v3-prospective"
FACTS={
    "team_goal":{"previous_setback","previous_venue_eligible","target_scored_four_of_five","opponent_conceded_four_of_five_at_venue"},
    "ldem":{"favorite_previous_setback","favorite_conceded_two_away","favorite_scored_four_of_five","outsider_wins_gt_losses","outsider_seven_goals","outsider_scored_four_of_five","outsider_scored_two_home"},
}
def key(r):
    return "|".join((r["match_id"],r["method"],r["side"]))

def freshness(work,now):
    stamp=timestamp(work.get("updated_at")); scan=timestamp(work.get("scan_generated_at")); hist=timestamp(work.get("history_generated_at"))
    return bool(work.get("protocol")=="academy-v3" and work.get("status")=="fresh" and stamp and scan and hist
                and hist.date()==now.date() and hist<=scan<=stamp<=now and now-scan<=timedelta(minutes=45))

def decide(r,review,now):
    """Strict admission only on match day; never use preview for admission."""
    return _check(r,review,now,match_day_only=True)


def _check(r,review,now,*,match_day_only):
    """Shared current-evidence validation, without projecting future facts."""
    try:
        method,side=r["method"],r["side"]; ident=r["research_identity"]
        kick=timestamp(r["kickoff_datetime_utc"]); checked=timestamp(review.get("reviewed_at"))
        if (method not in FACTS or side not in ("home","away") or (method=="ldem" and side!="away")
            or type(r["division"]) is not int or r["division"] not in (1,2)
            or not kick or not checked or not checked<=now<kick-timedelta(minutes=10) or (match_day_only and now.date()!=kick.date())
            or checked.date()!=now.date() or review.get("protocol")!=PROTOCOL
            or any(review.get(k)!=r[k] for k in ("match_id","method","side","division","research_identity","kickoff_datetime_utc","flags"))
            or r.get("structural_admission") is not True or r.get("history_refresh_required") is True or r.get("fixture_hold") or r.get("negative_top_evidence")
            or set(r["flags"])!=FACTS[method] or not all(v is True for v in r["flags"].values())):return False
        # Independently sourced calendar evidence, not merely the provider label.
        ev=review.get("fixture_evidence"); day=kick.date().isoformat()
        official=official_context(r,r.get("official_context_snapshot") or {},now)
        fixture_auto=official["fixture"] is True or verified_fixture(r,r.get("official_fixture_check") or {},now)
        if ev is not None:
            if (not evidence_ok(ev,day) or ev.get("confirmed") is not True or ev.get("competition_type")!="league"
                or ev.get("division")!=r["division"] or ev.get("research_identity")!=ident
                or timestamp(ev.get("kickoff_datetime_utc"))!=kick):return False
        elif not fixture_auto:return False
        claims=review["claims"]
        if not isinstance(claims,list):return False
        home,away=ident["home_team_id"],ident["away_team_id"]; target=home if side=="home" else away
        fixture=Match(day,home,away,(0,0),None); league=ident["league_id"]
        strength=disparity(r)["decision"]
        # The expert route always needs the five-season joint disparity proof;
        # a manual claim cannot substitute for it.
        if r.get("structural_admission_basis")=="expert_with_five_season_evidence" and strength is not True:return False
        qualitative=evaluate_qualitative(r,now,strength,official["fixture"])
        if method=="team_goal":
            from .qualitative_context_v3 import club_level
            other="away" if side=="home" else "home"
            opponent=(r.get("structural_dossiers") or {}).get(other) or {}
            # The approved TOP4 exception is conditional, not a generic
            # manual shortcut. Recalculate all three proofs at admission.
            if club_level(opponent,ident,other)==4 and (
                qualitative.get("appropriate_opponent",{}).get("profile_basis")
                !="approved_top4_lower_half_defensive_weakness"):
                return False
        for criterion in LDEM_CONTEXT if method=="ldem" else TOP_CONTEXT:
            v=(stake(claims,fixture,league,target,defend_only=method=="ldem" and not ldem_gain_allowed(now.date().isoformat())) if criterion=="stake"
               else claim(claims,fixture,league,home if criterion.startswith("outsider_") else target,criterion))
            # A matching explicit claim (even negative or invalid) cannot be
            # overridden by automatic support. Only absent claims may be filled.
            team=home if criterion.startswith("outsider_") else target
            provided=any(isinstance(c,dict) and (c.get("league"),c.get("day"),c.get("home"),c.get("away"),c.get("team"),c.get("criterion"))
                         ==(league,day,home,away,team,criterion) for c in claims)
            if not provided and criterion=="relative_strength":v=strength
            if not provided and criterion=="stake":v=official["stake"]
            if not provided and criterion in qualitative:v=qualitative[criterion]["decision"]
            if v is not True:return False
        return True
    except (TypeError,KeyError,AttributeError,ValueError):
        return False

def admitted_stake_direction(row,review,now):
    """Called only after decide() passes. Respect the manual-claim precedence."""
    if row["method"]!="ldem" or not ldem_gain_allowed(now.date().isoformat()):
        return None
    ident=row["research_identity"]
    home,away=ident["home_team_id"],ident["away_team_id"]
    day=timestamp(row["kickoff_datetime_utc"]).date().isoformat()
    exact=[c for c in review["claims"] if isinstance(c,dict)
           and (c.get("league"),c.get("day"),c.get("home"),c.get("away"),c.get("team"),c.get("criterion"))
           ==(ident["league_id"],day,home,away,away,"stake")]
    if exact:
        return exact[0]["direction"] if len(exact)==1 else None
    official=official_context(row,row.get("official_context_snapshot") or {},now)
    return (official.get("evidence") or {}).get("direction") if official["stake"] is True else None


def queue_missing(r,review,now):
    """Keep automatic successes distinct from manual evidence conflicts."""
    missing=list(r.get("missing") or [])
    try:
        ident=r["research_identity"]; day=timestamp(r["kickoff_datetime_utc"]).date().isoformat()
        home,away=ident["home_team_id"],ident["away_team_id"]
        target=ident[r["side"]+"_team_id"]; league=ident["league_id"]
        fixture=Match(day,home,away,(0,0),None)
        claims=review.get("claims",[])
        if not isinstance(claims,list):return list(dict.fromkeys(missing+["review_conflict"]))
        for criterion in LDEM_CONTEXT if r["method"]=="ldem" else TOP_CONTEXT:
            team=home if criterion.startswith("outsider_") else target
            provided=any(isinstance(c,dict) and (c.get("league"),c.get("day"),c.get("home"),c.get("away"),c.get("team"),c.get("criterion"))
                         ==(league,day,home,away,team,criterion) for c in claims)
            if provided:
                verdict=(stake(claims,fixture,league,target,defend_only=r["method"]=="ldem" and not ldem_gain_allowed(now.date().isoformat())) if criterion=="stake"
                         else claim(claims,fixture,league,team,criterion))
                if verdict is not True:missing.append(criterion)
        ev=review.get("fixture_evidence")
        if ev is not None and (not evidence_ok(ev,day) or ev.get("confirmed") is not True or ev.get("competition_type")!="league"
                or ev.get("division")!=r["division"] or ev.get("research_identity")!=ident
                or timestamp(ev.get("kickoff_datetime_utc"))!=timestamp(r["kickoff_datetime_utc"])):
            missing.append("league_fixture_verification")
    except (TypeError,KeyError,AttributeError,ValueError):
        missing.append("review_conflict")
    if not missing:missing.append("review_conflict")
    return list(dict.fromkeys(missing))


# Triage is purely advisory: it never changes decide(), a category, or a
# historical observation. Prioritise work on already approved TOP clubs.
REVIEW_STAGES = (
    "awaiting_match_day", "certified_context_pending", "certified_opponent_pending",
    "approved_target_pending", "unclassified_target",
    "documented_block", "fixture_hold", "history_hold",
)


def review_stage(row):
    if row.get("fixture_hold"):
        return "fixture_hold"
    if row.get("history_refresh_required") is True:
        return "history_hold"
    status = row.get("structural_status")
    dossiers = row.get("structural_dossiers") or {}
    target = dossiers.get(row.get("side"), {})
    if (row.get("negative_top_evidence") or target.get("ordinary_opponent_profile")
            or status in ("documented_non_top12", "user_approved_level_ineligible",
                          "structural_evidence_conflict")):
        return "documented_block"
    if row.get("structural_admission") is True:
        return "certified_context_pending"
    if target.get("certified") is True:
        return "certified_opponent_pending"
    if target.get("user_approved_level"):
        return "approved_target_pending"
    return "unclassified_target"


def stake_research_status(row):
    """Advisory only. Distinguish missing official evidence from a documented
    insufficient gap without changing the admission verdict."""
    if "stake" not in (row.get("missing") or []):
        return None
    official=(row.get("automatic_context") or {}).get("official") or {}
    diagnostic=official.get("stake_diagnostic") or {}
    status=diagnostic.get("status")
    if official.get("fixture") is True and official.get("stake") is True:
        return "review_conflict"
    if (official.get("fixture") is True and official.get("stake") is None
            and status in ("outside_approved_gap","crossing_not_proven",
                           "missing_direct_competitor_fixtures","no_eligible_strategic_boundary")):
        return status
    preliminary=row.get("stake_gap_precheck") or {}
    if (preliminary.get("admission_use") is False and preliminary.get("stake_verified") is False
            and preliminary.get("calendar_verified") is False and preliminary.get("status") in (
                "potential_gap_calendar_required","outside_reviewed_gaps_only","no_reviewed_eligible_boundary")):
        return preliminary["status"]
    return "official_context_unverified"


def review_triage(queue):
    stages = Counter(x["review_stage"] for x in queue)
    cohorts = {}
    for method in FACTS:
        for division in (1, 2):
            rows = [r for r in queue if r["method"] == method and r["division"] == division]
            cohorts[f"{method}_D{division}"] = {
                "total": len(rows),
                "stages": dict(Counter(r["review_stage"] for r in rows)),
                "missing_criteria": dict(Counter(c for r in rows for c in set(r["missing"]))),
                "stake_research_status": dict(Counter(v for r in rows if (v:=stake_research_status(r)))),
            }
    return {"stages": {s: stages[s] for s in REVIEW_STAGES}, "cohorts": cohorts,
            "stake_research_status":dict(Counter(v for r in queue if (v:=stake_research_status(r))))}


def empty():
    return {"protocol":PROTOCOL,"observations":{}}

def validate(state):
    if state.get("protocol")!=PROTOCOL or not isinstance(state.get("observations"),dict):
        raise ValueError("Invalid V3 state; never reset")
    automation_status_v3.validate_rechecks(state)
    for k,item in state["observations"].items():
        at=timestamp(item.get("admitted_at"))
        if not at or key(item["row"])!=k or not decide(item["row"],item["review"],at):
            raise ValueError("Invalid frozen V3 observation")
        if "stake_direction" in item and (item["stake_direction"] not in ("defend","gain") or
                item["stake_direction"]!=admitted_stake_direction(item["row"],item["review"],at)):
            raise ValueError("Invalid frozen LDEM stake direction")

def score_for(r,archive,now):
    kick=timestamp(r["kickoff_datetime_utc"]); ident=r["research_identity"]
    if not kick or now<=kick:return None
    matches=[v for v in archive if isinstance(v,dict) and v.get("id")==r["match_id"]]
    if len(matches)!=1:return None
    a=matches[0]
    if (a.get("status")!="finished" or a.get("source_catalogue")!="PitchAPI /leagues" or
        a.get("date")!=kick.date().isoformat() or any(a.get(k)!=ident.get(k) for k in ("league_id","season","home_team_id","away_team_id"))):return None
    result=[a.get("score_home"),a.get("score_away")]
    return result if all(type(g) is int and g>=0 for g in result) else None

def build(state,work,reviews,archive,now):
    validate(state)
    if reviews.get("protocol")!=PROTOCOL or not isinstance(reviews.get("reviews"),dict):raise ValueError("Invalid V3 reviews")
    fresh=freshness(work,now); active=set(); queue=[]
    rows=work.get("rows",[]) if fresh else []
    counts=Counter(key(r) for r in rows)
    # Reviews can never bypass the fresh worklist, and each observation is frozen once.
    for r in rows:
        k=key(r); review=reviews["reviews"].get(k)
        if review is None:
            review={v:r[v] for v in ("match_id","method","side","division","research_identity","kickoff_datetime_utc","flags")}
            review.update(protocol=PROTOCOL,reviewed_at=now.isoformat(),claims=[])
        ok=counts[k]==1 and decide(r,review,now)
        if ok:
            p=state["observations"].get(k)
            if p is None:
                p=state["observations"][k]={"row":r,"review":review,"admitted_at":now.isoformat()}
                direction=admitted_stake_direction(r,review,now)
                if direction in ("defend","gain"):p["stake_direction"]=direction
            if p["row"]["kickoff_datetime_utc"]==r["kickoff_datetime_utc"] and p["row"]["research_identity"]==r["research_identity"]:active.add(k)
        else:
            item={k:r.get(k) for k in ("match_id","league","home_team","away_team","kickoff_datetime_utc","method","side","division","missing","structural_status","structural_admission_basis","flags","complementary","automatic_context","current_points","history_refresh_required","history_evidence","same_day_archived_ids","stake_gap_precheck")}
            # Display machine-verified evidence separately, not as strict admission.
            kick=timestamp(r["kickoff_datetime_utc"])
            # This is a separate, non-admission state. Validate *today's*
            # evidence, never simulate a future timestamp or freeze a pick.
            ready=bool(counts[k]==1 and kick and now.date()<kick.date()
                       and not r.get("missing") and _check(r,review,now,match_day_only=False))
            item["missing"]=[] if ready else queue_missing(r,review,now)
            item["review_stage"]="awaiting_match_day" if ready else review_stage(r)
            item["stake_research_status"]=stake_research_status(item)
            if ready:
                item["next_check_date"]=kick.date().isoformat()
                item["readiness"]="all_current_criteria_verified_recheck_required"
            queue.append(item)
    queue.sort(key=lambda r: (REVIEW_STAGES.index(r["review_stage"]),
        r["stake_research_status"] in ("outside_approved_gap","outside_reviewed_gaps_only"), r["kickoff_datetime_utc"], r["match_id"], r["method"], r["side"]))
    automation_status_v3.update_rechecks(state,work,active,fresh,now)
    validate(state)
    a=list(archive.values()) if isinstance(archive,dict) else archive
    result=[]
    for k,p in state["observations"].items():
        r=p["row"]; score=score_for(r,a,now)
        item={v:r[v] for v in ("match_id","league","home_team","away_team","kickoff_datetime_utc","method","side","division")}
        item.update(admitted_at=p["admitted_at"],outcome=outcome(r["method"],r["side"],score),final_score=score,current_verified=k in active)
        if r["method"]=="ldem":item["stake_direction"]=p.get("stake_direction")
        item["prematch_recheck"]=automation_status_v3.check_status(k,r,state,now)
        result.append(item)
    return dict(protocol=PROTOCOL,updated_at=now.isoformat(),status="fresh" if fresh else "unavailable",
                prematch_control=dict(window_minutes=60,cutoff_minutes=10,extra_api_calls=0,
                    source="existing_scanner_cycle",fresh_scan=fresh),performance=automation_status_v3.performance(result),
                scan_generated_at=work.get("scan_generated_at"),history_generated_at=work.get("history_generated_at"),
                production_selections=0,rows=result,queue=queue,review_triage=review_triage(queue) if fresh else None,stats_collector=work.get("stats_collector") if fresh else None,stake_gap_research=work.get("stake_gap_research") if fresh else None,
                counts=work.get("counts",{}) if fresh else None,official_table_crosscheck=work.get("official_table_crosscheck") if fresh else None,france_table_crosscheck=work.get("france_table_crosscheck") if fresh else None,england_table_crosscheck=work.get("england_table_crosscheck") if fresh else None,spain_table_crosscheck=work.get("spain_table_crosscheck") if fresh else None,germany_table_crosscheck=work.get("germany_table_crosscheck") if fresh else None,italy_table_crosscheck=work.get("italy_table_crosscheck") if fresh else None,portugal_table_crosscheck=work.get("portugal_table_crosscheck") if fresh else None,belgium_table_crosscheck=work.get("belgium_table_crosscheck") if fresh else None,switzerland_table_crosscheck=work.get("switzerland_table_crosscheck") if fresh else None,denmark_table_crosscheck=work.get("denmark_table_crosscheck") if fresh else None,netherlands_table_crosscheck=work.get("netherlands_table_crosscheck") if fresh else None,championship_table_crosscheck=work.get("championship_table_crosscheck") if fresh else None,france_official_calendar=work.get("france_official_calendar") if fresh else None,context_coverage=work.get("context_coverage") if fresh else None,qualitative_coverage=work.get("qualitative_coverage") if fresh else None,official_round_collection=work.get("official_round_collection") if fresh else None,targeted_calendar_collection=work.get("targeted_calendar_collection") if fresh else None,structural_target_priorities=work.get("structural_target_priorities",[]) if fresh else [],structural_opponent_priorities=work.get("structural_opponent_priorities",[]) if fresh else [])

def main():
    p=argparse.ArgumentParser()
    for arg in ("worklist","archive","state","reviews","report"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    if a.state.exists()!=a.report.exists():raise ValueError("V3 state/report pair incomplete")
    if a.state.exists() and not a.reviews.exists():raise ValueError("Missing V3 reviews")
    state=json.loads(a.state.read_text()) if a.state.exists() else empty()
    reviews=json.loads(a.reviews.read_text()) if a.reviews.exists() else {"protocol":PROTOCOL,"reviews":{}}
    report=build(state,json.loads(a.worklist.read_text()),reviews,json.loads(a.archive.read_text()),datetime.now(timezone.utc))
    for path,data in ((a.state,state),(a.report,report),(a.reviews,reviews)):
        if path==a.reviews and path.exists():continue
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"strict":len(report["rows"]),"queue":len(report["queue"])}))

if __name__=="__main__":main()
