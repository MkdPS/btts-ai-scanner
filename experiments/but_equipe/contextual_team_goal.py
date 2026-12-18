"""Independent research engine: one specified team to score in regulation time.

Distinguishes general contextual screening from the separate home-after-away
setback experiment. Numerical scores and Elo are project hypotheses, not a
replica of a proprietary method. No production imports, odds or bet placement.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from itertools import groupby
from math import isfinite
from urllib.parse import urlparse

from team_goal import Match, TeamGame, PILOT_LEAGUES, THRESHOLD, MIN_TOTAL, MIN_VENUE, MIN_LEAGUE, PRIOR_MATCHES, wilson

VERSION = "team-goal-context-v2-experimental"
PILOT_START, PILOT_END = "2026-11-01", "2026-12-17"
ELO_INITIAL, ELO_K, ELO_HOME = 1500.0, 20.0, 60.0
ELO_GAP = 100.0  # Fixed exploratory assumption, NOT a proven structural hierarchy.
CLAIMS = {
    "relative_level": {"medium", "high", "low"},
    "sporting_stakes": {"title", "qualification", "promotion", "survival", "important_position", "none"},
    "urgency": {"immediate", "not_immediate"},
    "stake_direction": {"defend", "gain"},
    "opponent_fit": {"compatible", "incompatible"},
    "competition_format": {"regular_league", "playoffs"},
}


def iso_timestamp(value):
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def source_url(value):
    if not isinstance(value, str):
        return False
    try:
        url = urlparse(value)
        # Provenance only; this does not prove that the linked claim is true.
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
    except ValueError:
        return False


def assess_context(review, fixture_id, team_id, kickoff, observed_at):
    """Three states: missing evidence, documented rejection, documented review.

    Caller/reviewer must independently check actual sources; the function only
    checks the record schema and chronology, never certifies the source content.
    """
    if not isinstance(review, dict) or review.get("match_id") != fixture_id or review.get("team_id") != team_id:
        return {"status": "incomplete", "missing": list(CLAIMS), "reasons": [], "claims": {}}
    raw = review.get("claims")
    if not isinstance(raw, dict):
        raw = {}
    missing, rejected, recorded = [], [], {}
    values = {}
    for key, allowed in CLAIMS.items():
        claim = raw.get(key)
        if not isinstance(claim, dict):
            missing.append(key); continue
        value = claim.get("value")
        at = iso_timestamp(claim.get("observed_at"))
        if (not isinstance(value, str) or value not in allowed or at is None
                or at > observed_at or at >= kickoff
                or not source_url(claim.get("source_url"))
                or not isinstance(claim.get("reason"), str) or not claim["reason"].strip()):
            missing.append(key); continue
        recorded[key] = {k:claim[k] for k in ("value","observed_at","source_url","reason")}
        values[key] = value
    reject_values = {"relative_level":"low", "sporting_stakes":"none", "urgency":"not_immediate",
                     "opponent_fit":"incompatible", "competition_format":"playoffs"}
    rejected = [key for key, value in reject_values.items() if values.get(key) == value]
    status = "rejected" if rejected else "incomplete" if missing else "documented_review"
    return {"status":status,"missing":missing,"reasons":rejected,"claims":recorded,
            "source_contents_verified_by_engine":False}


def target_score(target, opponent, prior, side, cutoff_day):
    """Same symmetric four-part index as the original home-team prototype."""
    if side not in ("home", "away"):
        raise ValueError("invalid target venue")
    if any(x.day >= cutoff_day for x in (*target,*opponent,*prior)):
        raise ValueError("same-day/future data")
    target=sorted(target,key=lambda x:x.day);opponent=sorted(opponent,key=lambda x:x.day)
    home=side=="home"
    tv=[g for g in target if g.home==home][-10:]
    ov=[g for g in opponent if g.home!=home][-10:]
    samples={"target_total":len(target),"opponent_total":len(opponent),"target_venue":len(tv),
             "opponent_venue":len(ov),"league_prior":len(prior)}
    if min(len(target),len(opponent))<MIN_TOTAL or min(len(tv),len(ov))<MIN_VENUE or len(prior)<MIN_LEAGUE:
        return {"status":"insufficient_history","samples":samples,"score":None}
    base=sum((g.hg if home else g.ag)>0 for g in prior)/len(prior)
    def smooth(games,pred):
        return (sum(pred(g) for g in games)+PRIOR_MATCHES*base)/(len(games)+PRIOR_MATCHES)
    comp={"target_scores_at_venue":smooth(tv,lambda g:g.gf>0),
          "opponent_concedes_at_venue":smooth(ov,lambda g:g.ga>0),
          "target_scores_recently":sum(g.gf>0 for g in target[-5:])/5,
          "opponent_concedes_recently":sum(g.ga>0 for g in opponent[-5:])/5}
    score=100*sum(w*v for w,v in zip((.40,.35,.15,.10),comp.values()))
    ppg_gap=sum(g.points for g in target)/len(target)-sum(g.points for g in opponent)/len(opponent)
    return {"status":"scored","samples":samples,"score":score,"passes_score":score>=THRESHOLD,
            "components":comp,"league_target_goal_frequency":base,"ppg_gap":ppg_gap,
            "last_match_away_setback":not target[-1].home and target[-1].points<3,
            "target_last_two_venue_scored":sum(g.gf>0 for g in tv[-2:]),
            "opponent_last_two_venue_conceded":sum(g.ga>0 for g in ov[-2:])}


def elo_batch(ratings, matches):
    """Update after all matches on a day: no same-day games inform forecasts."""
    change=defaultdict(float)
    for m in matches:
        home,away=ratings.get(m.home,ELO_INITIAL),ratings.get(m.away,ELO_INITIAL)
        expected=1/(1+10**((away-home-ELO_HOME)/400))
        actual=1 if m.hg>m.ag else .5 if m.hg==m.ag else 0
        delta=ELO_K*(actual-expected)
        change[m.home]+=delta
        change[m.away]-=delta
    for team,delta in change.items():
        ratings[team]=ratings.get(team,ELO_INITIAL)+delta


def eligible_groups(rows):
    groups=defaultdict(list); reject=Counter(); duplicate_ids=set(); by_id={}; conflicted_groups=set()
    for row in rows:
        try:
            if not isinstance(row,dict): raise ValueError("invalid row")
            m=Match.from_record(row)
        except (TypeError,ValueError,KeyError):
            reject["invalid"]+=1; continue
        if m.league not in PILOT_LEAGUES:
            reject["outside_pilot"]+=1;continue
        if m.id in by_id:
            reject["duplicate"]+=1
            if m!=by_id[m.id]:
                duplicate_ids.add(m.id)
                conflicted_groups.update(((m.league,m.season),(by_id[m.id].league,by_id[m.id].season)))
            continue
        by_id[m.id]=m
    # All records for ambiguous IDs are excluded; their league-season is quarantined.
    if duplicate_ids:
        reject["conflicting_duplicate_ids"]=len(duplicate_ids)
    for m in by_id.values():
        group=(m.league,m.season)
        if group not in conflicted_groups:
            groups[group].append(m)
    for key,items in list(groups.items()):
        appearance=Counter((m.day,team) for m in items for team in (m.home,m.away))
        if max(appearance.values(),default=0)>1:
            reject["ambiguous_day_league_season"]+=1
            del groups[key]
    return groups,dict(reject)


def _metric(entries):
    n=len(entries);won=sum(entries)
    return {"n":n,"won":won,"lost":n-won,"rate_pct":round(100*won/n,2) if n else None,
            "wilson_95_nominal_pct":wilson(won,n)}


def pilot(rows,start=PILOT_START,end=PILOT_END):
    groups,rejected=eligible_groups(rows)
    metrics=defaultdict(list);counts=Counter()
    for games in groups.values():
        prev=[];hist=defaultdict(list);ratings={}
        for day,batch in groupby(sorted(games,key=lambda x:(x.day,x.id)),key=lambda x:x.day):
            matches=list(batch)
            if start<=day<=end:
                for m in matches:
                    counts["matches"]+=1
                    for side,t,o,won in (("home",m.home,m.away,m.hg>0),("away",m.away,m.home,m.ag>0)):
                        counts["team_targets"]+=1
                        result=target_score(hist[t],hist[o],prev,side,day)
                        if result["status"]!="scored":
                            counts["insufficient"]+=1;continue
                        gap=ratings.get(t,ELO_INITIAL)-ratings.get(o,ELO_INITIAL)
                        metrics["eligible_"+side].append(won)
                        metrics["eligible_both_venues"].append(won)
                        if gap>=ELO_GAP:
                            metrics["relative_level_proxy_only"].append(won)
                        if result["passes_score"]:
                            metrics["score_75_"+side].append(won)
                            metrics["score_75_both_venues"].append(won)
                            if gap>=ELO_GAP:
                                metrics["score_75_level_proxy_"+side].append(won)
                                metrics["score_75_level_proxy_both_venues"].append(won)
                            if side=="home" and result["last_match_away_setback"] and gap>=ELO_GAP:
                                metrics["home_setback_plus_level_proxy"].append(won)
            elo_batch(ratings,matches)
            for m in matches:
                hist[m.home].append(TeamGame(day,True,m.hg,m.ag))
                hist[m.away].append(TeamGame(day,False,m.ag,m.hg))
                prev.append(m)
    labels=("eligible_home","eligible_away","eligible_both_venues","score_75_home","score_75_away",
            "score_75_both_venues","relative_level_proxy_only","score_75_level_proxy_home",
            "score_75_level_proxy_away","score_75_level_proxy_both_venues","home_setback_plus_level_proxy")
    return {"version":VERSION,"start":start,"end":end,"threshold":THRESHOLD,
            "elo_gap":ELO_GAP,"league_seasons":len(groups),"archive_matches":sum(map(len,groups.values())),
            "counts":dict(counts),"rejected":rejected,"metrics":{k:_metric(metrics[k]) for k in labels},
            "complete_context":"not_evaluable","roi":None,"score_is_probability":False}


def scan(rows,fixtures,reviews,observed_at):
    """Read-only prospective watchlist with evidenced manual review, not bets.

    Fixture IDs, team IDs and league/season must come from the provider. The
    archive is date-only; use exclusively days before this observation in UTC,
    including for later fixtures in the seven-day window.
    """
    if observed_at is None or observed_at.utcoffset() is None:
        raise ValueError("timezone-aware observation required")
    asof=observed_at.astimezone(timezone.utc)
    cutoff=asof.date().isoformat()
    groups,rejected=eligible_groups(rows)
    lookup=defaultdict(list)
    for r in reviews:
        if isinstance(r,dict) and isinstance(r.get("match_id"),str) and isinstance(r.get("team_id"),str):
            lookup[(r["match_id"],r["team_id"])].append(r)
    diagnostics=Counter();results=[];observations=[]
    fixture_ids=Counter(f.get("id") for f in fixtures if isinstance(f,dict) and isinstance(f.get("id"),str))
    for fixture in fixtures:
        if not isinstance(fixture,dict):
            diagnostics["invalid_fixture"]+=1;continue
        key_fields=[fixture.get(k) for k in ("id","league_id","season","home_team_id","away_team_id")]
        ko=iso_timestamp(fixture.get("time_utc"))
        if (any(not isinstance(x,str) or not x for x in key_fields) or
                fixture.get("status") not in {"scheduled","not_started","upcoming"} or
                ko is None or ko<=asof or ko>=asof+timedelta(days=7) or key_fields[3]==key_fields[4]):
            diagnostics["unverified_upcoming_fixture"]+=1;continue
        match_id,league,season,home,away=key_fields
        if fixture_ids[match_id]!=1:
            diagnostics["duplicate_fixture"]+=1;continue
        games=groups.get((league,season))
        if not games:
            diagnostics["unsupported_or_missing_league_season"]+=1;continue
        prev=[g for g in games if g.day<cutoff]
        if any(g.id==match_id for g in games):
            diagnostics["fixture_already_in_final_archive"]+=1;continue
        hist=defaultdict(list);ratings={}
        for _,batch in groupby(sorted(prev,key=lambda x:(x.day,x.id)),key=lambda x:x.day):
            daily=list(batch);elo_batch(ratings,daily)
            for m in daily:
                hist[m.home].append(TeamGame(m.day,True,m.hg,m.ag))
                hist[m.away].append(TeamGame(m.day,False,m.ag,m.hg))
        for side,t,o in (("home",home,away),("away",away,home)):
            r=target_score(hist[t],hist[o],prev,side,cutoff)
            if r["status"]!="scored":
                diagnostics["insufficient_team_history"]+=1;continue
            passes=r["passes_score"]
            if not passes:
                diagnostics["below_threshold"]+=1
            gap=ratings.get(t,ELO_INITIAL)-ratings.get(o,ELO_INITIAL)
            review_list=lookup.get((match_id,t),[])
            review=assess_context(review_list[0] if len(review_list)==1 else None,match_id,t,ko,asof) if passes else {"status":"below_threshold","missing":[],"reasons":[],"claims":{}}
            observation={"match_id":match_id,"team_id":t,"opponent_id":o,"side":side,"league_id":league,"season":season,
                "kickoff_utc":ko.isoformat(),"observed_at":asof.isoformat(),"model_version":VERSION,
                "team_name":fixture.get("home_team" if side=="home" else "away_team"),
                "opponent_name":fixture.get("away_team" if side=="home" else "home_team"),
                "score":r["score"],"passes_score":passes,"score_is_probability":False,"samples":r["samples"],"components":r["components"],
                "elo_gap":round(gap,2),"relative_level_proxy":gap>=ELO_GAP,
                "home_setback_variant":side=="home" and r["last_match_away_setback"],
                "context":review,"research_status":review["status"],
                "source_contents_verified_by_engine":False,"production_selection":False}
            observations.append(observation)
            if passes: results.append(observation)
    return {"version":VERSION,"observed_at":asof.isoformat(),"archive_cutoff_exclusive":cutoff,
            "threshold":THRESHOLD,"watchlist":results,"observations":observations,"diagnostics":dict(diagnostics),"archive_rejections":rejected,
            "production_selections":0,"note":"Documented manual context is not automatically verified; all rows are research only."}


def settle_observations(snapshot, rows, settled_as_of=None):
    """Evaluate immutable research observations; never revise or create predictions."""
    now=settled_as_of or datetime.now(timezone.utc)
    if now.utcoffset() is None: raise ValueError("timezone-aware settlement required")
    cutoff=now.astimezone(timezone.utc).date().isoformat()
    groups,rejections=eligible_groups(rows)
    final={m.id:m for matches in groups.values() for m in matches if m.day<cutoff}
    metrics=defaultdict(list);counts=Counter();seen=set()
    for r in snapshot.get("observations",[]):
        if not isinstance(r,dict):
            counts["invalid_observation"]+=1;continue
        ko=iso_timestamp(r.get("kickoff_utc"));at=iso_timestamp(r.get("observed_at"))
        score=r.get("score");passes=r.get("passes_score")
        if (ko is None or at is None or at>=ko or at>now or r.get("model_version")!=VERSION
                or r.get("production_selection") is not False or r.get("side") not in {"home","away"}
                or type(score) not in (int,float) or not isfinite(score) or not 0<=score<=100
                or type(passes) is not bool or passes!=(score>=THRESHOLD)):
            counts["invalid_observation"]+=1;continue
        key=(r.get("match_id"),r.get("team_id"),r.get("model_version"))
        if any(not isinstance(x,str) or not x for x in key) or key in seen:
            counts["invalid_or_duplicate"]+=1;continue
        seen.add(key)
        match=final.get(key[0])
        if match is None:
            counts["pending_or_missing_final"]+=1;continue
        home=r["side"]=="home"
        if (match.day!=ko.date().isoformat() or match.league!=r.get("league_id") or match.season!=r.get("season")
                or (match.home if home else match.away)!=key[1]
                or (match.away if home else match.home)!=r.get("opponent_id")):
            counts["fixture_identity_or_date_conflict"]+=1;continue
        won=(match.hg if home else match.ag)>0
        counts["settled"]+=1
        metrics["all_observed"].append(won)
        metrics["score_75" if passes else "below_75"].append(won)
        if passes and r.get("relative_level_proxy") is True:
            metrics["score_75_level_proxy"].append(won)
            if r.get("home_setback_variant") is True:
                metrics["home_setback_level_proxy"].append(won)
    labels=("all_observed","score_75","below_75","score_75_level_proxy","home_setback_level_proxy")
    return {"version":VERSION,"counts":dict(counts),"archive_rejections":rejections,
            "metrics":{k:_metric(metrics[k]) for k in labels},"roi":None,"production_selections":0}


def fixtures_from_scanner_snapshot(rows, snapshot, observed_at):
    """Optional bridge to existing scanner results, not full worldwide coverage.

    The published scanner payload has names but no team IDs. Require a unique
    exact league/name pair in the pilot archive, never guess a fuzzy match.
    """
    when=iso_timestamp(snapshot.get("generated_at"))
    if when is None or when>observed_at or (observed_at-when)>timedelta(hours=2):
        raise ValueError("scanner snapshot missing, future, or stale")
    indexes=defaultdict(lambda:defaultdict(set))
    for row in rows:
        try:
            if not isinstance(row,dict): raise ValueError("invalid row")
            m=Match.from_record(row)
        except (TypeError,ValueError,KeyError):
            continue
        if m.league not in PILOT_LEAGUES or m.day>=observed_at.date().isoformat():
            continue
        league=row.get("league_name")
        if not isinstance(league,str):
            continue
        for side,team in (("home",m.home),("away",m.away)):
            info=row.get(side+"_team")
            if isinstance(info,dict) and isinstance(info.get("name"),str):
                indexes[league][(m.league,m.season,info["name"])].add(team)
    fixtures=[];diagnostics=Counter()
    for f in snapshot.get("all_matches",[]):
        if not isinstance(f,dict) or f.get("status") not in {"scheduled","not_started","upcoming"}:
            continue
        league,home,away=f.get("league"),f.get("home_team"),f.get("away_team")
        index=indexes.get(league,{})
        if not index:
            diagnostics["league_outside_pilot_or_missing"]+=1;continue
        possibilities=[]
        for (lid,season,name),ids in index.items():
            opp=index.get((lid,season,away),set())
            if name==home and len(ids)==len(opp)==1 and ids!=opp:
                possibilities.append((lid,season,next(iter(ids)),next(iter(opp))))
        if len(possibilities)!=1:
            diagnostics["ambiguous_or_unmatched_identity"]+=1;continue
        lid,season,hid,aid=possibilities[0]
        fixtures.append({"id":f.get("match_id"),"league_id":lid,"season":season,
                         "home_team_id":hid,"away_team_id":aid,"home_team":home,"away_team":away,
                         "status":f.get("status"),"time_utc":f.get("kickoff_datetime_utc")})
    return fixtures,dict(diagnostics)


def read_archive(path):
    with open(path,encoding="utf-8") as f:
        if path.endswith(".tsv"):
            return list(csv.DictReader(f,delimiter="\t"))
        data=json.load(f)
        return list(data.values()) if isinstance(data,dict) else data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("--fixtures",help="JSON list of normalized upcoming fixtures (optional)")
    p.add_argument("--scanner-snapshot",help="Optional existing scanner snapshot, exact-name bridge")
    p.add_argument("--reviews",help="JSON list of dated context reviews")
    p.add_argument("--settle",help="Read-only result check of an immutable observation report")
    args=p.parse_args()
    rows=read_archive(args.archive)
    if sum(bool(x) for x in (args.fixtures,args.scanner_snapshot,args.settle))>1:
        p.error("choose one mode")
    if args.settle:
        with open(args.settle,encoding="utf-8") as f: snapshot=json.load(f)
        report=settle_observations(snapshot,rows)
    elif args.fixtures or args.scanner_snapshot:
        now=datetime.now(timezone.utc)
        bridge={}
        if args.scanner_snapshot:
            with open(args.scanner_snapshot,encoding="utf-8") as f: snapshot=json.load(f)
            fixtures,bridge=fixtures_from_scanner_snapshot(rows,snapshot,now)
        else:
            with open(args.fixtures,encoding="utf-8") as f: fixtures=json.load(f)
        reviews=[]
        if args.reviews:
            with open(args.reviews,encoding="utf-8") as f: reviews=json.load(f)
        report=scan(rows,fixtures,reviews,now)
        report["fixture_bridge_diagnostics"]=bridge
        report["fixtures_received"]=len(fixtures)
    else:
        report=pilot(rows)
    print(json.dumps(report,indent=2,ensure_ascii=False))
