"""Research-only first-half market comparison on a matched chronological cohort.

Target: at least one goal in the first half, including 45+ stoppage time.
Every evaluated target and feature is based on reconciled goal events.
"""
import argparse
import json
from collections import Counter
from itertools import groupby
from math import exp, isfinite
from pathlib import Path

from app.first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from app.historical_stats import build_team_history, first_half_inputs
from experiments.model_validation.chronological import (
    TRAIN_END, TEST_END, THRESHOLD, calibrated, clean_archive, fit_calibration, metrics, sigmoid,
)
from experiments.model_validation.dixon_coles import time_weight
from experiments.model_validation.pilot import LEAGUES as PILOT_LEAGUES, first_half_candidate, smooth, valid_events

PRIOR_MATCHES=5
RIDGE=.01
FEATURES=("league_rate","venue_market_rate","recent_venue_rate","last5_smoothed","current","poisson_goals")


def verified_flags(games,events):
    verified={}
    for r in games:
        goals=valid_events(r,events)
        if goals is not None and all(type(g.get("minute_added",0)) is int
            and g.get("minute_added",0)>=0 and (g.get("minute_added",0)==0 or g["minute"] in (45,90))
            for g in goals):
            verified[r["id"]]=goals
    # Match incidence and attributed first-half goal counts, not full-time goals.
    counts={}
    for r in games:
        if r["id"] in verified:
            first=[g for g in verified[r["id"]] if g["minute"]<=45]
            counts[r["id"]]=(sum(g["team_id"]==r["home_team_id"] for g in first),
                             sum(g["team_id"]==r["away_team_id"] for g in first))
    return verified,{key:sum(value)>0 for key,value in counts.items()},counts


def venue_features(match,prior,flags,counts,base,pair):
    """Fixed market-rate, recency and first-half goal-count features."""
    valid=[r for r in prior if r["id"] in flags]
    if len(valid)<30:
        return None
    hv=[r for r in valid if r["home_team_id"]==match["home_team_id"]]
    av=[r for r in valid if r["away_team_id"]==match["away_team_id"]]
    if min(len(hv),len(av))<5:
        return None
    smoothed=[smooth(sum(flags[r["id"]] for r in venue)/len(venue),len(venue),base) for venue in (hv,av)]
    def temporal_rate(venue):
        weights=[time_weight(r["date"],match["date"]) for r in venue]
        return (sum(w*flags[r["id"]] for w,r in zip(weights,venue))+PRIOR_MATCHES*base)/(sum(weights)+PRIOR_MATCHES)
    recent=[temporal_rate(venue) for venue in (hv,av)]
    last5=smooth((pair[0]["last5_form"]+pair[1]["last5_form"])/200,10,base)
    # League-specific first-half goal intensities (not full-time or xG).
    hm=sum(counts[r["id"]][0] for r in valid)/len(valid)
    am=sum(counts[r["id"]][1] for r in valid)/len(valid)
    if min(hm,am)<=0:
        # Degenerate league-side history: decline to compare this model rather
        # than invent a rate. Audit the matched-cohort exclusion.
        return None
    home_attack=smooth(sum(counts[r["id"]][0] for r in hv)/len(hv),len(hv),hm)
    away_defence=smooth(sum(counts[r["id"]][0] for r in av)/len(av),len(av),hm)
    away_attack=smooth(sum(counts[r["id"]][1] for r in av)/len(av),len(av),am)
    home_defence=smooth(sum(counts[r["id"]][1] for r in hv)/len(hv),len(hv),am)
    poisson=1-exp(-(home_attack*away_defence/hm+away_attack*home_defence/am))
    # Minima are conservative ranking scores, not calibrated probabilities.
    # A 75 concordance requires each venue recurrence AND recent-form
    # component to reach the same pre-specified threshold; no post-hoc tuning.
    return {"recent_venue_rate":100*sum(recent)/2,"last5_smoothed":100*last5,
            "venue_min":100*min(smoothed),
            "concordant_recent":100*min(recent[0],recent[1],last5),
            "poisson_goals":100*poisson}


def collect(archive,events,end=TEST_END):
    groups,exclusions=clean_archive(archive,end)
    included=event_verified=0
    rows=[]
    for (league,season),games in sorted(groups.items()):
        days=Counter((r["date"],t) for r in games for t in (r["home_team_id"],r["away_team_id"]))
        if max(days.values())>1:
            exclusions["ambiguous_team_date_rows"]+=len(games);continue
        included+=len(games)
        verified,flags,counts=verified_flags(games,events)
        event_verified+=len(verified)
        prior=[]
        for day,batch in groupby(sorted(games,key=lambda r:(r["date"],r["id"])),key=lambda r:r["date"]):
            batch=list(batch)
            if len(prior)>=30:
                hist=build_team_history(prior,verified)
                teams=hist["teams"]
                past_flags=[flags[r["id"]] for r in prior if r["id"] in flags]
                if len(past_flags)>=30:
                    base=sum(past_flags)/len(past_flags)
                    for r in batch:
                        h,a=teams.get(r["home_team_id"]),teams.get(r["away_team_id"])
                        if not h or not a or r["id"] not in flags:continue
                        pair=first_half_inputs(h,a)
                        if not pair:continue
                        direct=first_half_candidate(r,prior,flags)
                        if direct is None:continue
                        extra=venue_features(r,prior,flags,counts,base,pair)
                        if extra is None:
                            exclusions["degenerate_candidate_rows"]+=1;continue
                        current=calculate_first_half_score(FirstHalfTeamStats(**pair[0]),FirstHalfTeamStats(**pair[1]))["score"]
                        rows.append(dict(extra,id=r["id"],date=day,league=league,outcome=flags[r["id"]],
                            current=current,league_rate=100*base,venue_market_rate=direct))
            prior.extend(batch)
    return rows,{"archive_rows":len(archive),"eligible_domestic_rows":included,
                 "verified_goal_event_rows":event_verified,"excluded":dict(exclusions)}


def feature_vector(row):
    values=[row[k] for k in FEATURES]
    if any(type(v) not in (int,float) or not isfinite(v) or not 0<=v<=100 for v in values):
        raise ValueError("Invalid complete first-half feature vector")
    return [1.]+[(v-50)/25 for v in values]


def fit_logistic(train):
    """Fixed ridge logistic model fit only on training examples.

    Feature scales and penalty chosen before the replay. The average-loss
    gradient uses a conservative fixed step with bounded input coordinates.
    """
    if len(train)<100 or len({r["outcome"] for r in train})<2:
        return None
    matrix=[(feature_vector(r),int(r["outcome"])) for r in train]
    n=len(matrix)
    beta=[0.]*(len(FEATURES)+1)
    for _ in range(1200):
        gradient=[0.]+[RIDGE*b for b in beta[1:]]
        for x,y in matrix:
            residual=(sigmoid(sum(a*b for a,b in zip(x,beta)))-y)/n
            for i,z in enumerate(x):gradient[i]+=residual*z
        beta=[b-.15*g for b,g in zip(beta,gradient)]
        if max(map(abs,gradient))<1e-8: break
    return beta


def predict_logistic(row,beta):
    if len(beta)!=len(FEATURES)+1 or any(not isfinite(x) for x in beta):
        raise ValueError("Invalid fixed model parameters")
    return 100*sigmoid(sum(a*b for a,b in zip(feature_vector(row),beta)))


def evaluate(rows,train_end=TRAIN_END):
    train=[r for r in rows if r["date"]<=train_end]
    test=[dict(r) for r in rows if r["date"]>train_end]
    params=fit_logistic(train)
    calibration=fit_calibration([(r["current"],r["outcome"]) for r in train])
    if params is None or calibration is None:
        raise ValueError("Insufficient independent training rows")
    for r in test:
        r["logistic_combination"]=predict_logistic(r,params)
        r["calibrated_current"]=calibrated(r["current"],calibration)
    models=("current","league_rate","venue_market_rate","calibrated_current","recent_venue_rate",
            "last5_smoothed","venue_min","concordant_recent","poisson_goals","logistic_combination")
    # Conservative minimums and raw production score are not probabilities.
    scores={"current","venue_min","concordant_recent"}
    scopes={"all":test,"december":[r for r in test if r["date"]>="2026-12-01"],
            "outside_original_pilot":[r for r in test if r["league"] not in PILOT_LEAGUES]}
    return {"training_n":len(train),"test_leagues":len({r["league"] for r in test}),
            "features":FEATURES,"logistic_parameters":params,"calibration_parameters":calibration,
            "scopes":{scope:{m:metrics(rs,m,m not in scores) for m in models} for scope,rs in scopes.items()}}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path);parser.add_argument("events",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    archive=json.loads(args.archive.read_text());events=json.loads(args.events.read_text())
    rows,quality=collect(list(archive.values()) if isinstance(archive,dict) else archive,events)
    report={"protocol":"first-half-recurrence-v1","train_end":TRAIN_END,"test_end":TEST_END,
            "threshold":THRESHOLD,"half_life_days":90,"prior_matches":PRIOR_MATCHES,"ridge":RIDGE,
            "quality":quality,"first_half":evaluate(rows),
            "notes":["Historical replay overlaps previous pilot, not a prospective trial.",
                     "Whole first-half market target; verified events incl. half-time stoppage.",
                     "Strictly earlier calendar days; fixed thresholds and features, training-only fits.",
                     "Matched population for all 10 alternatives; three heuristic scores are not probabilities.",
                     "No odds, xG, lineups, motivation labels or profitability claim. No automatic promotion."]}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({m:{k:r[k] for k in ("evaluated","selected","won","lost","hit_rate","brier","log_loss")}
                       for m,r in report["first_half"]["scopes"]["all"].items()},indent=2))
    print("Quality:",quality)

if __name__=="__main__":
    main()
