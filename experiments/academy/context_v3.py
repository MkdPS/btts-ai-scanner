"""Deterministic context checks approved 27 December 2026.

Only structural disparity and objective same-round stake can be decided here.
Official calendar/standings snapshots are independent sourced inputs; the
provider's calculated points table is never promoted to official evidence.
"""
from datetime import timedelta
from collections import Counter
from math import isfinite
from urllib.parse import urlparse
import json
from pathlib import Path
from app.prospective_audit import timestamp
from .protocol_v3 import ldem_gain_allowed

SCHEMA="academy-v3-official-context-v1"
APPROVAL_DATE="2026-12-27"
TARGETED_APPROVAL_DATE="2026-12-28"
SPFL_EUROPE_SOURCE="https://spfl.co.uk/news/fixtures-qa-51267"
# Competition-specific official domains. An unknown domain never passes.
OFFICIAL={
    "l_2L6d1F":{"proleague.be"},
    "l_4d6Bwl":{"sfl.ch"},
    "l_4QexZg":{"ligaportugal.pt"},
    "l_4WFCIZ":{"premierleague.com"},
    "l_1LMdEO":{"spfl.co.uk"},
    "l_1Isor4":{"bundesliga.com"},
    "l_0ErfuF":{"laliga.com"},
    "l_3kyHLd":{"laliga.com"},  # RFEF rules are validated separately.
    "l_0ALvwF":{"legaseriea.it"},
    "l_3FJFUl":{"ligue1.com","ligue1.fr","lfp.fr"},
    "l_0aEfof":{"uaeproleague.ae"},
}

def official_url(url,league):
    try:
        p=urlparse(url)
        return p.scheme=="https" and not p.username and not p.password and any(
            p.hostname==domain or p.hostname.endswith("."+domain) for domain in OFFICIAL.get(league,set()))
    except (TypeError,AttributeError,ValueError):
        return False

def verified_rule_source(snapshot,now):
    # Segunda rules include reserve-team restrictions; do not infer them
    # from a calendar or a generic official URL.
    if snapshot.get('league_id') == 'l_3kyHLd':
        from .reviewed_segunda_context import valid_rules
        return valid_rules(snapshot,now)
    # Explicit user approval applies only to the exact 2026/27 French D1
    # rule set; it never broadens the official domain whitelist.
    if snapshot.get("rules_basis") is not None:
        from .france_stake_rules_v3 import matches_approval
        return matches_approval(snapshot,now)
    # Scottish 2026/27 league places 2–3 qualify for Conference League;
    # rank 3 is the conservative boundary. Cup/UEFA redistribution is not inferred.
    if snapshot.get("league_id")=="l_1LMdEO":
        boundaries=snapshot.get("boundaries")
        if isinstance(boundaries,list):
            european=[b for b in boundaries if isinstance(b,dict) and b.get("kind") in ("champions_league","europa","conference")]
            if european and (snapshot.get("season")!="2026/2027" or snapshot.get("division")!=1
                    or european!=[{"rank":3,"kind":"conference"}]
                    or snapshot.get("european_rules_source")!=SPFL_EUROPE_SOURCE):
                return False
    return official_url(snapshot.get("rules_source"),snapshot.get("league_id"))


def load(path):
    if not path or not Path(path).exists():return {"schema":SCHEMA,"snapshots":[],"fixture_checks":[]}
    v=json.loads(Path(path).read_text())
    if v.get("schema")!=SCHEMA or not isinstance(v.get("snapshots"),list) or not isinstance(v.get("fixture_checks",[]),list):raise ValueError("Invalid official context registry")
    return v

def merge_registries(seed, refreshed):
    """Refreshed official context input is separate from application code.
    Duplicate entries are deliberately kept so ambiguous evidence fails closed.
    """
    return {"schema":SCHEMA,"snapshots":seed.get("snapshots",[])+refreshed.get("snapshots",[]),
            "fixture_checks":seed.get("fixture_checks",[])+refreshed.get("fixture_checks",[])}


def active_registry(registry, now):
    """Keep the source history, but expire dated positive table snapshots.

    Stale verified standings cannot support a new selection and must not
    veto a fresh official collection. Explicit negatives, malformed/future
    timestamps, competing current snapshots and all manual fixture checks
    remain blocking. No existing freshness window is extended.
    """
    def expired(snapshot):
        stamp=timestamp(snapshot.get("as_of"))
        return (snapshot.get("verified") is True and stamp is not None
                and now-stamp>timedelta(hours=24)
                and all(official_url(snapshot.get(k),snapshot.get("league_id"))
                        for k in ("table_source","calendar_source"))
                and verified_rule_source(snapshot,now))
    return {**registry,"snapshots":[s for s in registry.get("snapshots",[]) if not expired(s)]}


def market_rows(d):
    rows=[r for r in d.get("season_market_comparisons",[]) if r.get("effective_date") is None
          and r.get("historical_roster_matches_archive") is True]
    if len({r.get("season_start") for r in rows})!=len(rows):return {}
    return {r["season_start"]:r for r in rows}

def rank_rows(d):
    rows=d.get("official_final_observations") if d.get("official_final_recurrence") else d.get("secondary_final_observations") if d.get("secondary_final_recurrence") else []
    years=d.get("expected_seasons",[])
    if not rows and (d.get("country")=="EN" or d.get("division")==2):
        rows=d.get("official_final_observations",[])+d.get("secondary_final_observations",[])
        if d.get("division")==2 and any(r.get("stage")!="overall_final" for r in rows):
            return {}
    rows=[r for r in rows if r.get("season") in years]
    if len({r["season"] for r in rows})!=len(rows):return {}
    return {r["season"]:r for r in rows}

def disparity(row):
    """4/5 jointly superior seasons, strictly better final and market ranks.
    No extra valuation-ratio cutoff. Same-level, TOP4 and ties remain manual.
    Never turn absence of a TOP category into inferior status automatically.
    """
    try:
        d=row["structural_dossiers"];side=row["side"]
        target,other=d[side],d["away" if side=="home" else "home"]
        years=target["expected_seasons"]
        tm,om=market_rows(target),market_rows(other);tr,orr=rank_rows(target),rank_rows(other)
        expert=None
        if row.get("structural_admission_basis")=="expert_with_five_season_evidence":
            from .structural_dossiers_v3 import expert_match_levels
            expert=expert_match_levels(row) if row.get("structural_admission") is True else None
        if expert and expert.get("d2_relegation_evidence"):
            mixed=expert["d2_relegation_evidence"]
            return dict(decision=True,comparison=mixed["comparisons"],comparison_basis=mixed["policy"],
                        target_level=expert["target_level"],
                        opponent_level=None if expert["opponent_level"]=="HORS_TOP" else expert["opponent_level"],
                        ordinary_opponent=expert["opponent_level"]=="HORS_TOP",classification_basis=expert)
        excluded=expert.get("opponent_d2_season") if expert else None
        if excluded is not None:
            # Partial final archive is valid only for this separately approved
            # D2 case. No D2 ranks enter the D1 comparison.
            orr={r["season"]:r for r in other.get("official_final_observations",[])+other.get("secondary_final_observations",[])}
        comparisons=[]
        for y in years:
            if y==excluded:continue
            if not all(y in x for x in (tm,om,tr,orr)):continue
            t,o=tm[y],om[y]
            vals=(t.get("eur_m"),o.get("eur_m"),t.get("rank_max"),o.get("rank_min"),tr[y].get("rank"),orr[y].get("rank"))
            if not all(type(v) in (int,float) and isfinite(v) and v>0 for v in vals):continue
            comparisons.append(dict(season=y,target_rank=vals[4],opponent_rank=vals[5],target_eur_m=vals[0],opponent_eur_m=vals[1],
                target_market_rank_max=vals[2],opponent_market_rank_min=vals[3],joint_superiority=vals[4]<vals[5] and vals[2]<vals[3] and vals[0]>vals[1]))
        levels={"TOP1":1,"TOP2":2,"TOP3":3,"TOP4":4}
        tl=levels.get(target.get("certified_level"));ol=levels.get(other.get("certified_level"))
        certified=(row.get("structural_admission") is True and target.get("certified") is True
                   and tl in (1,2,3) and ((other.get("certified") is True and ol and tl<ol) or other.get("ordinary_opponent_profile")))
        if row.get("structural_admission_basis")=="expert_with_five_season_evidence":
            certified=bool(expert)
        expected_count=4 if excluded is not None else 5
        pass_=bool(certified and years==other.get("expected_seasons") and len(years)==5
                   and len(comparisons)==expected_count and sum(x["joint_superiority"] for x in comparisons)>=4)
        return {"decision":True if pass_ else None,"comparison":comparisons,
                "target_level":expert["target_level"] if expert else target.get("certified_level"),
                "opponent_level":(expert["opponent_level"] if expert["opponent_level"]!="HORS_TOP" else None) if expert else other.get("certified_level"),
                "ordinary_opponent":expert["opponent_level"]=="HORS_TOP" if expert else bool(other.get("ordinary_opponent_profile")),
                "classification_basis":expert}
    except (KeyError,TypeError,AttributeError,ValueError):
        return {"decision":None,"comparison":[]}

def official_context(row, snapshot, now):
    """Verify an official table and either a complete round or targeted calendar.

    Since the 28 Dec approval, verify every club within three points of the
    target (all clubs that can change relative rank in one game), rather than
    require unrelated fixtures. Unknown tie-breaks cannot prove crossing.
    """
    out={"fixture":None,"stake":None,"evidence":None}
    if now.date().isoformat()<APPROVAL_DATE:return out
    try:
        ident=row["research_identity"];league=ident["league_id"];kick=timestamp(row["kickoff_datetime_utc"])
        asof=timestamp(snapshot["as_of"])
        if (not kick or not asof or not asof<=now<kick or now-asof>timedelta(hours=24)
            or any(snapshot.get(k)!=v for k,v in (("league_id",league),("season",ident["season"]),("division",row["division"])))
            or not all(official_url(snapshot.get(k),league) for k in ("table_source","calendar_source"))
            or not verified_rule_source(snapshot,now)
            or snapshot.get("verified") is not True):return out
        sources=snapshot.get("calendar_sources",[snapshot["calendar_source"]])
        if not isinstance(sources,list) or not sources or not all(official_url(v,league) for v in sources):return out
        standings=snapshot["standings"];fixtures=snapshot["fixtures"];boundaries=snapshot["boundaries"]
        if not isinstance(standings,list) or not isinstance(fixtures,list) or not isinstance(boundaries,list):return out
        ids=[t["team_id"] for t in standings]
        if not isinstance(snapshot.get("round_id"),str) or not snapshot["round_id"]:return out
        if (len(ids)<6 or len(set(ids))!=len(ids) or set(ids)!=set(row.get("context_roster_ids",[]))
            or [t["rank"] for t in standings]!=list(range(1,len(ids)+1))
            or any(type(t.get("points")) is not int or type(t.get("played")) is not int or t["played"]<0 for t in standings)
            or [t["points"] for t in standings]!=sorted((t["points"] for t in standings),reverse=True)):return out
        simplified=now.date().isoformat()>=TARGETED_APPROVAL_DATE
        mode=snapshot.get("calendar_mode","complete_round")
        if mode not in ("complete_round","targeted"):return out
        targeted=mode=="targeted"
        if targeted and (not simplified or snapshot.get("completed_match_reconciled") is not True):return out
        # Verified partial coverage must contain only known teams, each at most
        # once. The older complete-round input retains its original contract.
        teams=[f[k] for f in fixtures for k in ("home_team_id","away_team_id")]
        if (len({f["match_id"] for f in fixtures})!=len(fixtures)
                or not set(teams)<=set(ids) or any(v!=1 for v in Counter(teams).values())
                or (not targeted and Counter(teams)!=Counter(ids))):return out
        for f in fixtures:
            if "source_url" in f and f["source_url"] not in sources:return out
            k=timestamp(f.get("kickoff_datetime_utc"))
            if not k or f.get("round_id")!=snapshot["round_id"]:return out
            if f.get("status")=="finished":
                if k>=asof or f.get("included_in_standings") is not True:return out
            elif f.get("status")!="not_started" or k<=now or k-now>timedelta(days=7):return out
        match=[f for f in fixtures if f["match_id"]==row["match_id"]]
        if len(match)!=1 or match[0]["status"]!="not_started" or any(match[0].get(k)!=ident[k] for k in ("home_team_id","away_team_id")) or timestamp(match[0]["kickoff_datetime_utc"])!=kick:return out
        out["fixture"]=True
        t=ident[row["side"]+"_team_id"];rank=ids.index(t)+1;points=standings[rank-1]["points"]
        if league=="l_3kyHLd" and t in snapshot.get("reserve_sources",{}):
            # Reserve survival also depends on the parent club; no automatic
            # stake approval for reserve targets.
            out["stake_diagnostic"]={"status":"reserve_target_requires_manual_review"}
            return out
        pts={v["team_id"]:v["points"] for v in standings}
        # Any absent club farther than three points from the target cannot
        # change its relative position, whatever the single-game results.
        # All potentially rank-changing competitors need verified fixtures.
        omitted=set(ids)-set(teams)
        competitors={tid for tid,p in pts.items() if tid!=t and abs(p-points)<=3}
        if targeted and competitors.intersection(omitted):
            out["stake_diagnostic"]={"status":"missing_direct_competitor_fixtures",
                "team_ids":sorted(competitors.intersection(omitted))}
            return out
        from .stake_rank_scenarios import calculate
        possibilities=calculate(pts,t,fixtures)
        if possibilities is None:return out
        reviewed_boundaries=[]
        verified_stakes=[]
        expanded_ldem=row["method"]=="ldem" and ldem_gain_allowed(now.date().isoformat())
        for b in boundaries:
            cutoff=b["rank"];kind=b["kind"]
            kinds=("title","champions_league","europa","conference","survival","promotion")+(("playoff",) if simplified else ())
            if type(cutoff) is not int or not 1<=cutoff<len(ids) or kind not in kinds:continue
            if rank<=cutoff:
                rival=standings[cutoff];gap=points-rival["points"];direction="defend"
                valid=(possibilities["0"]["possible_worst_rank_without_tiebreak"]>cutoff
                       and possibilities["3"]["possible_best_rank_even_with_adverse_ties"]<=cutoff)
            elif row["method"]=="team_goal" or expanded_ldem:
                rival=standings[cutoff-1];gap=rival["points"]-points;direction="gain"
                valid=possibilities["3"]["possible_best_rank_even_with_adverse_ties"]<=cutoff
            else:continue
            # Gap alone never passes. At 0/3 points a strict crossing can
            # still be proved in some configurations; equality alone needs
            # independently documented tie-break evidence/manual review.
            gap_eligible=(0<=gap<=3 if simplified else 0<gap<3)
            reviewed_boundaries.append(dict(kind=kind,boundary_rank=cutoff,direction=direction,
                gap_points=gap,gap_eligible=gap_eligible,crossing_proven=valid))
            if not valid or not gap_eligible:continue
            evidence={"kind":kind,"direction":direction,"boundary_rank":cutoff,
                      "target_rank":rank,"target_points":points,"rival_team_id":rival["team_id"],"rival_points":rival["points"],
                      "gap_points":gap,"urgency":"maximum" if gap<=1 else "strong",
                      "calendar_mode":mode,"direct_competitor_ids":sorted(competitors),
                      "table_source":snapshot["table_source"],"calendar_source":snapshot["calendar_source"],
                      "rules_source":snapshot["rules_source"],"rules_basis":snapshot.get("rules_basis","official"),"as_of":snapshot["as_of"],"rank_scenarios":possibilities}
            verified_stakes.append(evidence)
            if not expanded_ldem:break
        if verified_stakes:
            # Keep one exclusive cohort; preserve both directions as evidence.
            selected=next((v for v in verified_stakes if v["direction"]=="defend"),verified_stakes[0])
            out.update(stake=True,evidence=selected)
            if expanded_ldem:out["verified_stakes"]=verified_stakes
        # Diagnostic only: a missing/negative automated stake is not a manual
        # override, nor does it relax any of the approved admission gates.
        if out["stake"] is True:
            status="verified"
        elif not reviewed_boundaries:
            status="no_eligible_strategic_boundary"
        elif not any(b["gap_eligible"] for b in reviewed_boundaries):
            status="outside_approved_gap"
        else:
            status="crossing_not_proven"
        out["stake_diagnostic"]={"status":status,"boundaries":reviewed_boundaries}
        return out
    except (KeyError,TypeError,AttributeError,ValueError):
        return {"fixture":None,"stake":None,"evidence":None}

def verified_fixture(row, check, now):
    try:
        kick=timestamp(row["kickoff_datetime_utc"]); ident=row["research_identity"]
        reviewed=timestamp(check["reviewed_at"])
        return bool(kick and reviewed and reviewed<=now<kick and now-reviewed<=timedelta(days=7)
            and check.get("confirmed") is True and check.get("competition_type")=="league"
            and check.get("division")==row["division"] and check.get("research_identity")==ident
            and check.get("match_id")==row["match_id"] and timestamp(check.get("kickoff_datetime_utc"))==kick
            and official_url(check.get("source_url"),ident["league_id"]))
    except (TypeError,KeyError,AttributeError,ValueError):
        return False


def research_deferred_outside_gap(row, now):
    """Suppress only optional documentary work for a freshly proven gap.
    The admission decision and the standing structural inventory stay intact.
    Missing/expired/conflicting evidence must never suppress research.
    """
    snapshot = row.get("official_context_snapshot")
    if not isinstance(snapshot, dict):
        return False
    current = official_context(row, snapshot, now)
    diagnostic = current.get("stake_diagnostic") or {}
    return (current.get("fixture") is True and current.get("stake") is None
            and diagnostic.get("status") == "outside_approved_gap")


def structural_opponent_priorities(report,now):
    """Prioritise unresolved opponents of certified targets; never classify clubs."""
    if report.get("status")!="fresh":
        return []
    priorities={}
    for row in report.get("rows",[]):
        try:
            if (row.get("structural_status")!="structural_review_pending"
                    or row.get("structural_admission") is True
                    or row.get("fixture_hold") or row.get("negative_top_evidence")
                    or row.get("history_refresh_required") is True
                    or research_deferred_outside_gap(row,now)
                    or row.get("method") not in ("team_goal","ldem")
                    or row.get("side") not in ("home","away")):
                continue
            kick=timestamp(row["kickoff_datetime_utc"])
            if not kick or kick<=now:
                continue
            side=row["side"]; other="away" if side=="home" else "home"
            ident=row["research_identity"]; league=ident["league_id"]; season=ident["season"]
            target=row["structural_dossiers"][side]; opponent=row["structural_dossiers"][other]
            tid=ident[other+"_team_id"]
            if (target.get("certified") is not True or opponent.get("certified") is True
                    or opponent.get("ordinary_opponent_profile")
                    or any(d.get("league_id")!=league or d.get("season")!=season
                           or d.get("team_id")!=ident[s+"_team_id"]
                           for s,d in ((side,target),(other,opponent)))):
                continue
            key=(league,season,tid)
            pending=sorted(set(opponent.get("pending") or []))
            years=opponent.get("expected_seasons") or []
            market_years=opponent.get("comparable_season_market_years") or []
            path=opponent.get("historical_division_path") or []
            evidence=dict(club=row[other+"_team"],league_id=league,season=season,team_id=tid,
                division=row["division"],approved_level=opponent.get("user_approved_level"),
                pending=pending,market_years=sorted(set(market_years)),
                missing_market_years=sorted(set(years)-set(market_years)),
                documented_other_division_years=sorted({x["season_start"] for x in path
                    if x["division"]!=row["division"]}))
            p=priorities.setdefault(key,{"evidence":evidence,"matches":{}})
            # An inconsistent dossier must not be silently combined.
            if p["evidence"]!=evidence:
                p["conflict"]=True
                continue
            match=p["matches"].setdefault(row["match_id"],dict(match_id=row["match_id"],
                kickoff_datetime_utc=kick.isoformat(),certified_target=row[side+"_team"],methods=set()))
            if match["kickoff_datetime_utc"]!=kick.isoformat() or match["certified_target"]!=row[side+"_team"]:
                p["conflict"]=True
                continue
            match["methods"].add(row["method"])
        except (KeyError,TypeError,AttributeError,ValueError):
            continue
    results=[]
    for p in priorities.values():
        if p.get("conflict"):
            continue
        matches=sorted((dict(m,methods=sorted(m["methods"])) for m in p["matches"].values()),
                       key=lambda m:(m["kickoff_datetime_utc"],m["match_id"]))
        results.append(dict(p["evidence"],matches=matches,fixtures=len(matches),
                            first_kickoff=matches[0]["kickoff_datetime_utc"],
                            admission_use=False))
    return sorted(results,key=lambda p:(p["first_kickoff"],-p["fixtures"],p["league_id"],p["team_id"]))


def enrich(report,cache,registry,now):
    if report.get("status")!="fresh":return report
    from .qualitative_context_v3 import evaluate as evaluate_qualitative
    registry=active_registry(registry,now)
    counts=Counter(); qualitative_counts=Counter(); priorities={}
    for r in report["rows"]:
        ident=r["research_identity"];league=ident["league_id"]
        r["context_roster_ids"]=sorted(cache.get("leagues",{}).get(league,{}).get("teams",{}))
        matches=[s for s in registry.get("snapshots",[]) if s.get("league_id")==league and s.get("season")==ident["season"]]
        snapshot=matches[0] if len(matches)==1 else {}
        # An explicit conflicting fixture review must not be bypassed by a
        # targeted snapshot. Check all its included fixtures before freezing it.
        if snapshot.get("calendar_mode")=="targeted":
            for f in snapshot.get("fixtures",[]):
                reviews=[c for c in registry.get("fixture_checks",[]) if c.get("match_id")==f.get("match_id")]
                if not reviews:continue
                check_row={"match_id":f.get("match_id"),"division":r["division"],
                           "kickoff_datetime_utc":f.get("kickoff_datetime_utc"),
                           "research_identity":{"league_id":league,"season":ident["season"],
                               "home_team_id":f.get("home_team_id"),"away_team_id":f.get("away_team_id")}}
                if (len(reviews)!=1 or not verified_fixture(check_row,reviews[0],now)
                    or (f.get("official_fixture_id") is not None and reviews[0].get("official_fixture_id",f["official_fixture_id"])!=f["official_fixture_id"])):
                    snapshot={};break
        auto=official_context(r,snapshot,now)
        # Keep the precise official input frozen for independent re-evaluation.
        r["official_context_snapshot"]=snapshot if auto["fixture"] else None
        checks=[c for c in registry.get("fixture_checks",[]) if c.get("match_id")==r["match_id"]]
        check=checks[0] if len(checks)==1 else {}
        r["official_fixture_check"]=check if verified_fixture(r,check,now) else None
        r["automatic_context"]={"disparity":disparity(r),"official":auto,"fixture_check":bool(r["official_fixture_check"])}
        qualitative=evaluate_qualitative(r,now,r["automatic_context"]["disparity"]["decision"],auto["fixture"])
        r["automatic_context"]["qualitative"]=qualitative
        for name,value in qualitative.items():
            qualitative_counts[name]+=value["decision"] is True
        # Machine-verified evidence is not a missing criterion. Admission still
        # recalculates it and honours a contradictory explicit review.
        verified = set()
        if r["automatic_context"]["disparity"]["decision"] is True:verified.add("relative_strength")
        if auto["fixture"] is True or r["official_fixture_check"]:verified.add("league_fixture_verification")
        if auto["stake"] is True:verified.add("stake")
        verified.update(name for name,v in qualitative.items() if v["decision"] is True)
        if isinstance(r.get("missing"),list):
            r["missing"]=[v for v in r["missing"] if v not in verified]
        counts["disparity_verified"]+=r["automatic_context"]["disparity"]["decision"] is True
        counts["fixture_verified"]+=auto["fixture"] is True or bool(r["official_fixture_check"])
        counts["stake_verified"]+=auto["stake"] is True
        target=r.get("structural_dossiers",{}).get(r["side"],{})
        deferred = research_deferred_outside_gap(r,now)
        if deferred:
            counts["research_rows_deferred_outside_gap"] += 1
        if r.get("fixture_hold"):
            counts["research_rows_deferred_fixture_hold"] += 1
        if not deferred and not r.get("fixture_hold") and r.get("structural_status")=="structural_review_pending" and not target.get("certified") and not target.get("ordinary_opponent_profile"):
            key=(league,ident[r["side"]+"_team_id"])
            p=priorities.setdefault(key,dict(club=r[r["side"]+"_team"],league_id=league,team_id=key[1],division=r["division"],
                approved_level=target.get("user_approved_level"),pending=target.get("pending",[]),candidates=0,methods=[],first_kickoff=r["kickoff_datetime_utc"]))
            history_review=target.get("d2_division_history_review")
            if r["division"]==2 and isinstance(history_review,dict) and history_review.get("admission_use") is False:
                # The research queue should request only genuinely missing
                # history, not D2 valuations for seasons spent elsewhere.
                p["d2_history_review"]={k:history_review[k] for k in (
                    "known_division_years","missing_division_years","d1_membership_years",
                    "same_d2_membership_years","missing_d2_market_explained_by_other_division",
                    "missing_d2_market_unexplained") if k in history_review}
                p["d2_history_review"]["admission_use"]=False
            p["candidates"]+=1
            if r["method"] not in p["methods"]:p["methods"].append(r["method"])
            p["first_kickoff"]=min(p["first_kickoff"],r["kickoff_datetime_utc"])
    from .recent_opposition_priorities import build as opposition_priorities
    report["recent_opposition_priorities"]=opposition_priorities(report,now)
    report["structural_opponent_priorities"]=structural_opponent_priorities(report,now)
    report["context_coverage"]=dict(counts)
    report["qualitative_coverage"]=dict(qualitative_counts)
    report["structural_target_priorities"]=sorted(priorities.values(),key=lambda v:(v["approved_level"] is None,v["division"],-v["candidates"],v["first_kickoff"],v["club"]))
    return report
