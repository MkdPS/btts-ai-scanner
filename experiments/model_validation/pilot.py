"""Chronological pilot of two fixed candidate models, never production selection."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
from math import exp

from app.engine import btts_probability
from app.first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from app.historical_stats import build_team_history, btts_inputs, first_half_inputs, reconcile_goal_events

LEAGUES = frozenset({"l_3hvsne","l_47077Y","l_1Isor4","l_4DWyTT","l_0ErfuF","l_3kyHLd","l_0ahLw8","l_1W6idJ","l_3FJFUl","l_0275VP","l_4WFCIZ","l_0ALvwF","l_0jy5yE"})
START, END = "2026-11-01","2026-12-17"
THRESHOLD = 75
PRIOR = 5


def smooth(rate, n, prior_rate):
    return (rate*n+prior_rate*PRIOR)/(n+PRIOR)


def btts_candidate(inputs, h, a, prior):
    home_mean = sum(x["score_home"] for x in prior)/len(prior)
    away_mean = sum(x["score_away"] for x in prior)/len(prior)
    if min(home_mean, away_mean) <= 0:
        return None
    h_n,a_n=h["home"]["matches"],a["away"]["matches"]
    lh = smooth(inputs["attack_home"],h_n,home_mean)*smooth(inputs["defence_away"],a_n,home_mean)/home_mean
    la = smooth(inputs["attack_away"],a_n,away_mean)*smooth(inputs["defence_home"],h_n,away_mean)/away_mean
    return round(100*(1-exp(-lh))*(1-exp(-la)),2)


def valid_events(match, events):
    h,a=match["home_team_id"],match["away_team_id"]
    goals=reconcile_goal_events(events.get(match["id"]),match["score_home"],match["score_away"],h,a)
    if goals is None:
        return None
    if Counter(g.get("team_id") for g in goals) != Counter({h:match["score_home"],a:match["score_away"]}):
        # Counter equality ignores absent zero-valued keys on Python >=3.10.
        return None
    if any(not isinstance(g.get("minute"),int) or isinstance(g.get("minute"),bool)
           or not 1<=g["minute"]<=90 for g in goals):
        return None
    return goals


def first_half_candidate(match, prior, flags):
    valid=[r for r in prior if r["id"] in flags]
    if len(valid)<30:
        return None
    hv=[r for r in valid if r["home_team_id"]==match["home_team_id"]]
    av=[r for r in valid if r["away_team_id"]==match["away_team_id"]]
    if min(len(hv),len(av))<5:
        return None
    base=sum(flags[r["id"]] for r in valid)/len(valid)
    hr=smooth(sum(flags[r["id"]] for r in hv)/len(hv),len(hv),base)
    ar=smooth(sum(flags[r["id"]] for r in av)/len(av),len(av),base)
    return round(100*(hr+ar)/2,2)


def metrics(rows, probability):
    decided=len(rows)
    selected=[(score,win) for score,win in rows if score>=THRESHOLD]
    wins=sum(win for _,win in selected)
    return {"evaluated":decided,"selected":len(selected),"won":wins,"lost":len(selected)-wins,
            "hit_rate":round(100*wins/len(selected),2) if selected else None,
            "all_market_frequency":round(100*sum(win for _,win in rows)/decided,2) if decided else None,
            "brier":round(sum((score/100-win)**2 for score,win in rows)/decided,5) if probability and decided else None}


def run(archive, events):
    groups=defaultdict(list); seen=set(); exclusions=Counter()
    for source in archive:
        if source.get("league_id") not in LEAGUES:
            continue
        row=dict(source)
        try:
            if row["status"]!="finished" or date.fromisoformat(row["date"]).isoformat()!=row["date"]:
                raise ValueError()
            for field in ("score_home","score_away"):
                v=row[field]
                if isinstance(v,bool) or not str(v).isdigit(): raise ValueError()
                row[field]=int(v)
            if not all(row.get(k) for k in ("id","season","home_team_id","away_team_id")) or row["home_team_id"]==row["away_team_id"]:
                raise ValueError()
        except (ValueError,TypeError,KeyError):
            exclusions["invalid_row"]+=1; continue
        if row["id"] in seen:
            exclusions["duplicate_id"]+=1; continue
        seen.add(row["id"])
        groups[(row["league_id"],row["season"])].append(row)
    events_valid={}
    for matches in groups.values():
        for r in matches:
            g=valid_events(r,events)
            if g is not None: events_valid[r["id"]]=g
    flags={k:any(g["minute"]<=45 for g in goals) for k,goals in events_valid.items()}
    predictions=defaultdict(list)
    for games in groups.values():
        prior=[]
        for day,rows in groupby(sorted(games,key=lambda x:(x["date"],x["id"])),key=lambda x:x["date"]):
            batch=list(rows)
            count=Counter(team for r in batch for team in (r["home_team_id"],r["away_team_id"]))
            if max(count.values())>1:
                exclusions["ambiguous_league_season"]+=1;break
            if START<=day<=END and len(prior)>=30:
                hist=build_team_history(prior,events_valid)
                teams=hist["teams"]
                for r in batch:
                    h,a=teams.get(r["home_team_id"]),teams.get(r["away_team_id"])
                    if not h or not a:continue
                    inp=btts_inputs(h,a,hist["league_average_goals_per_team_match"])
                    if inp:
                        candidate=btts_candidate(inp,h,a,prior)
                        if candidate is not None:
                            won=r["score_home"]>0 and r["score_away"]>0
                            league=100*sum(x["score_home"]>0 and x["score_away"]>0 for x in prior)/len(prior)
                            for key,value in (("btts_current",btts_probability(**inp)),("btts_smoothed",candidate),("btts_league_baseline",league)):
                                predictions[key].append((value,won))
                    pair=first_half_inputs(h,a)
                    if pair and r["id"] in flags:
                        candidate=first_half_candidate(r,prior,flags)
                        if candidate is not None:
                            current=calculate_first_half_score(FirstHalfTeamStats(**pair[0]),FirstHalfTeamStats(**pair[1]))["score"]
                            league=100*sum(flags[x["id"]] for x in prior if x["id"] in flags)/sum(x["id"] in flags for x in prior)
                            for key,value in (("first_half_current",current),("first_half_venue_rate",candidate),("first_half_league_baseline",league)):
                                predictions[key].append((value,flags[r["id"]]))
            prior.extend(batch)
    return {"start":START,"end":END,"pilot_league_seasons":len(groups),"records":len(seen),"valid_event_matches":len(events_valid),"exclusions":dict(exclusions),
            "results":{key:metrics(rows,key!="first_half_current") for key,rows in predictions.items()},
            "late_goal":"Not reproducible from final event history; timestamped live observations required."}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive")
    parser.add_argument("events")
    args=parser.parse_args()
    with open(args.archive) as f:
        if args.archive.endswith(".tsv"):
            archive=list(csv.DictReader(f,delimiter="\t"))
        else:
            data=json.load(f)
            archive=list(data.values()) if isinstance(data,dict) else data
    with open(args.events) as f: events=json.load(f)
    print(json.dumps(run(archive,events),indent=2))
