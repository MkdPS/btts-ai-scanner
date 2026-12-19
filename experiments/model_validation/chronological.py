"""Research only: frozen chronological comparison, never production selection."""
import argparse
import json
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
from math import exp, log, sqrt
from pathlib import Path

from app.engine import btts_probability
from app.first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from app.historical_stats import build_team_history, btts_inputs, first_half_inputs
from experiments.model_validation.pilot import (
    LEAGUES as PILOT_LEAGUES, btts_candidate, first_half_candidate, smooth, valid_events,
)

# Explicit domestic competition catalogue whitelist; international competitions,
# cups, and the 1. Lig entry with country INT are excluded. Phase/playoff status
# is not independently verified by the provider's date-only archive.
DOMESTIC = frozenset("""
l_1rPvVD l_0F4I4F l_4MU9Yh l_3hvsne l_47077Y l_4MPd7x l_1XsMdH
l_1TTHxD l_1Isor4 l_3zsMpo l_4auCPk l_1pQOHK l_4DWyTT l_49KZaB
l_214sqK l_0uqFK8 l_4H43wr l_2L6d1F l_2tFk9k l_1qpFVw l_3fglZv
l_2EKrnc l_271pqa l_0ErfuF l_3kyHLd l_0ahLw8 l_1W6idJ l_0kSJLz
l_3v84VE l_4QexZg l_45VZuL l_16Sq13 l_3FJFUl l_0275VP l_0eg6C9
l_3Tn1kG l_4WFCIZ l_2Mh0jT l_46aZMC l_3UiOcj l_1Kknkl l_1LMdEO
l_1xXulJ l_4dzm4e l_0aEfof l_3wr44B l_3CB6qX l_0Lpz1f l_1D8Xrl
l_0ALvwF l_3qUkB8 l_0jy5yE l_4d6Bwl l_20pNSc l_3xwVF2 l_0S1uaf
l_2xBPKk l_49Zmno l_3hW1NO l_3yVUAO l_3Kf7Ni l_3Ci5Cg l_45xKXM
l_1SGwQT
""".split())
TRAIN_END, TEST_END = "2026-10-31", "2026-12-18"
THRESHOLD = 75
MARKETS = ("btts", "first_half")


def sigmoid(x):
    return 1 / (1 + exp(-max(-35., min(35., x))))


def fit_calibration(rows):
    """Fixed two-parameter logistic recalibration; ridge slope, no tuning."""
    if len(rows) < 100 or len({y for _, y in rows}) < 2:
        return None
    data = [((s-50)/25, int(y)) for s,y in rows]
    a, b = 0., 0.
    # Convex objective; fixed small ridge penalty prevents unstable slopes.
    # Fixed step with bounded features (|x|<=2) is safe for average loss.
    for _ in range(1600):
        da, db = 0., b/len(data)
        for x,y in data:
            residual = sigmoid(a+b*x)-y
            da += residual/len(data)
            db += residual*x/len(data)
        a -= .3*da
        b -= .3*db
        if max(abs(da),abs(db)) < 1e-8:
            break
    return [a,b]


def calibrated(score, params):
    return 100*sigmoid(params[0] + params[1]*(score-50)/25)


def market_venue_rate(match, prior, flags, base):
    home = [flags[r["id"]] for r in prior if r["home_team_id"]==match["home_team_id"] and r["id"] in flags]
    away = [flags[r["id"]] for r in prior if r["away_team_id"]==match["away_team_id"] and r["id"] in flags]
    if min(len(home),len(away)) < 5:
        return None
    return 100*(smooth(sum(home)/len(home),len(home),base)+smooth(sum(away)/len(away),len(away),base))/2


def clean_archive(archive, end):
    grouped, exclusions = defaultdict(list), Counter()
    seen = Counter(r.get("id") for r in archive if isinstance(r,dict))
    for r in archive:
        if not isinstance(r,dict):
            exclusions["invalid_row"]+=1; continue
        if r.get("league_id") not in DOMESTIC or r.get("source_catalogue")!="PitchAPI /leagues" or str(r.get("country","")).startswith("INT"):
            exclusions["outside_domestic_whitelist"]+=1; continue
        try:
            if (r["status"]!="finished" or date.fromisoformat(r["date"]).isoformat()!=r["date"]
                or not all(isinstance(r[k],str) and r[k] for k in ("id","season","home_team_id","away_team_id","country"))
                or r["home_team_id"]==r["away_team_id"]
                or any(type(r[k]) is not int or r[k]<0 for k in ("score_home","score_away"))):
                raise ValueError()
        except (ValueError,TypeError,KeyError):
            exclusions["invalid_row"]+=1; continue
        if r["date"]>end:
            exclusions["after_cutoff"]+=1; continue
        if seen[r["id"]]!=1:
            exclusions["duplicate_id"]+=1; continue
        grouped[(r["league_id"],r["season"])].append(r)
    return grouped, exclusions


def collect(archive, events, end):
    groups, exclusions = clean_archive(archive,end)
    rows = {k:[] for k in MARKETS}
    included, event_verified = 0, 0
    for (league,season),games in sorted(groups.items()):
        # Reject the entire affected league-season if a team plays twice on
        # one date or two IDs claim the same directed home/away/date fixture.
        times=Counter((r["date"],team) for r in games for team in (r["home_team_id"],r["away_team_id"]))
        if max(times.values())>1:
            exclusions["ambiguous_team_date_rows"]+=len(games); continue
        included+=len(games)
        verified={}
        for r in games:
            goals=valid_events(r,events)
            if goals is not None and all(type(g.get("minute_added",0)) is int
                and g.get("minute_added",0)>=0 and (g.get("minute_added",0)==0 or g["minute"] in (45,90))
                for g in goals):
                verified[r["id"]]=goals
        event_verified+=len(verified)
        fh={k:any(g["minute"]<=45 for g in v) for k,v in verified.items()}
        bt={r["id"]:r["score_home"]>0 and r["score_away"]>0 for r in games}
        prior=[]
        for day,batch in groupby(sorted(games,key=lambda r:(r["date"],r["id"])),key=lambda r:r["date"]):
            batch=list(batch)
            if len(prior)>=30:
                hist=build_team_history(prior,verified)
                teams=hist["teams"]
                bbase=sum(bt[r["id"]] for r in prior)/len(prior)
                fh_prior=[fh[r["id"]] for r in prior if r["id"] in fh]
                fbase=sum(fh_prior)/len(fh_prior) if len(fh_prior)>=30 else None
                for r in batch:
                    h,a=teams.get(r["home_team_id"]),teams.get(r["away_team_id"])
                    if not h or not a:continue
                    ident={"id":r["id"],"date":day,"league":league,"country":r["country"]}
                    inp=btts_inputs(h,a,hist["league_average_goals_per_team_match"])
                    if inp:
                        pois=btts_candidate(inp,h,a,prior)
                        direct=market_venue_rate(r,prior,bt,bbase)
                        if pois is not None and direct is not None:
                            rows["btts"].append(dict(ident,outcome=bt[r["id"]],
                                current=btts_probability(**inp),smoothed_poisson=pois,
                                venue_market_rate=direct,league_rate=100*bbase))
                    pair=first_half_inputs(h,a)
                    if pair and fbase is not None and r["id"] in fh:
                        direct=first_half_candidate(r,prior,fh)
                        if direct is not None:
                            rows["first_half"].append(dict(ident,outcome=fh[r["id"]],
                                current=calculate_first_half_score(FirstHalfTeamStats(**pair[0]),FirstHalfTeamStats(**pair[1]))["score"],
                                venue_market_rate=direct,league_rate=100*fbase))
            prior.extend(batch)
    return rows,{"archive_rows":len(archive),"eligible_domestic_rows":included,
                 "verified_goal_event_rows":event_verified,"excluded":dict(exclusions)}


def metrics(rows, key, probability):
    data=[(r[key],r["outcome"]) for r in rows]
    chosen=[y for score,y in data if score>=THRESHOLD]
    n=len(chosen); wins=sum(chosen)
    result={"evaluated":len(data),"selected":n,"won":wins,"lost":n-wins,
            "hit_rate":round(100*wins/n,2) if n else None,"wilson_95":None,
            "market_frequency":round(100*sum(y for _,y in data)/len(data),2) if data else None,
            "brier":None,"log_loss":None,"calibration_bins":[]}
    if n:
        p=wins/n; z=1.959963984540054; d=1+z*z/n
        center=(p+z*z/(2*n))/d; radius=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
        result["wilson_95"]=[round(100*max(0,center-radius),2),round(100*min(1,center+radius),2)]
    if probability and data:
        result["brier"]=round(sum((s/100-y)**2 for s,y in data)/len(data),6)
        result["log_loss"]=round(-sum(y*log(max(1e-6,s/100))+(1-y)*log(max(1e-6,1-s/100)) for s,y in data)/len(data),6)
        for lo,hi in ((0,50),(50,60),(60,70),(70,75),(75,80),(80,90),(90,101)):
            part=[(s,y) for s,y in data if lo<=s<hi]
            if part:
                result["calibration_bins"].append({"range":[lo,min(100,hi)],"n":len(part),
                    "mean_prediction":round(sum(s for s,_ in part)/len(part),2),
                    "observed":round(100*sum(y for _,y in part)/len(part),2)})
    return result


def compare(rows, train_end=TRAIN_END):
    report={}
    for market,records in rows.items():
        train=[r for r in records if r["date"]<=train_end]
        test=[dict(r) for r in records if r["date"]>train_end]
        models=["current","league_rate","venue_market_rate"]
        if market=="btts":models.append("smoothed_poisson")
        params=fit_calibration([(r["current"],r["outcome"]) for r in train])
        if params:
            models.append("calibrated_current")
            for r in test:r["calibrated_current"]=calibrated(r["current"],params)
        scopes={"all":test,"december":[r for r in test if r["date"]>="2026-12-01"],
                "outside_original_pilot":[r for r in test if r["league"] not in PILOT_LEAGUES]}
        report[market]={"training_n":len(train),"calibration_parameters":params,
                        "test_leagues":len({r["league"] for r in test}),
                        "scopes":{scope:{m:metrics(rs,m,not(m=="current" and market=="first_half"))
                                          for m in models} for scope,rs in scopes.items()}}
    return report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path); parser.add_argument("events",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    archive=json.loads(args.archive.read_text()); events=json.loads(args.events.read_text())
    rows,quality=collect(list(archive.values()) if isinstance(archive,dict) else archive,events,TEST_END)
    report={"protocol":"chronological-v2","train_end":TRAIN_END,"test_end":TEST_END,
            "threshold":THRESHOLD,"quality":quality,"markets":compare(rows),
            "late_goal":"Not evaluated: requires verified timestamped live observations.",
            "notes":["Historical replay, not unseen prospective data; previous pilot overlaps.",
                     "No odds, xG, lineups, or independent verification of fixture completeness.",
                     "Calibration fit only on targets through training cutoff, fixed score threshold.",
                     "Date-only history uses strictly earlier calendar days; equal-day fixtures never enter features.",
                     "Intervals descriptive, dependent matches; no automatic promotion."]}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({market:{"training":r["training_n"],"test_leagues":r["test_leagues"],
        "models":{key:{k:v[k] for k in ("evaluated","selected","won","lost","hit_rate","brier")}
                  for key,v in r["scopes"]["all"].items()}} for market,r in report["markets"].items()},indent=2))
    print(json.dumps(quality))

if __name__=="__main__":
    main()
