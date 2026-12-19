"""LDEM checklist research; exact observable criteria, strict context separately.

No inferred psychology, structural club class, sporting stakes or attacking
behaviour. Incomplete context never turns into a strict LDEM selection.
"""
import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from itertools import groupby
from math import sqrt
from pathlib import Path
from urllib.parse import urlparse

from app.engine import btts_probability
from app.historical_stats import build_team_history,btts_inputs
from experiments.model_validation.chronological import TRAIN_END, TEST_END, clean_archive
from app.prospective_audit import timestamp

THRESHOLD=75
VERSION="ldem-research-v1"
FACTS=("away_last_nonwin","away_conceded_last_two_away","home_wins_gt_losses_last_five",
       "home_seven_goals_last_five","home_scored_last_two_home")
CONTEXT=("favorite_structural_top","relative_strength","important_stakes","immediate_stakes",
         "favorite_scoring_capacity","outsider_offensive_behaviour","outsider_goal_distribution")
DIRECTIONS=("defend","gain")


def team_games(prior,team):
    """Only call with deduplicated and validated prior league-season matches."""
    return [(g["date"],g["home_team_id"]==team,
             g["score_home"] if g["home_team_id"]==team else g["score_away"],
             g["score_away"] if g["home_team_id"]==team else g["score_home"])
            for g in sorted(prior,key=lambda r:(r["date"],r["id"]))
            if team in (g["home_team_id"],g["away_team_id"])]


def factual_checklist(prior,home_id,away_id,cutoff):
    if home_id==away_id or any(g["date"]>=cutoff for g in prior):
        raise ValueError("Invalid teams or non-prior data")
    h,a=team_games(prior,home_id),team_games(prior,away_id)
    if len(h)<5 or len(a)<5:return None
    if len({r[0] for r in h})!=len(h) or len({r[0] for r in a})!=len(a):return None
    hh=[r for r in h if r[1]]
    aa=[r for r in a if not r[1]]
    if min(len(hh),len(aa))<2:return None
    last=h[-5:]
    wins=sum(r[2]>r[3] for r in last); losses=sum(r[2]<r[3] for r in last)
    total=sum(r[2] for r in last)
    goals_in_matches=sum(r[2]>0 for r in last)
    flags={
        "away_last_nonwin":a[-1][2]<=a[-1][3],
        "away_conceded_last_two_away":all(r[3]>0 for r in aa[-2:]),
        "home_wins_gt_losses_last_five":wins>losses,
        "home_seven_goals_last_five":total>=7,
        "home_scored_last_two_home":all(r[2]>0 for r in hh[-2:]),
    }
    return {"flags":flags,"passes":all(flags.values()),"evidence":{
        "away_last_match":list(a[-1]),"away_last_two_away":[list(r) for r in aa[-2:]],
        "home_last_five":[list(r) for r in last],"home_last_two_home":[list(r) for r in hh[-2:]],
        "home_goals_last_five":total,"home_matches_scored_last_five":goals_in_matches,
        "home_wins_last_five":wins,"home_losses_last_five":losses}}


def valid_url(value):
    try:
        p=urlparse(value)
        return p.scheme=="https" and bool(p.hostname) and not p.username and not p.password
    except (TypeError,ValueError,AttributeError):return False


def review_context(row,review,now):
    """Review-format gate, not independent fact-checking. No automatic truth.

    A review must identify the match/teams/kickoff and explicitly substantiate
    each contextual claim. Mandatory fields provide an evidence trail; a
    human must examine sources. No review or unsupported claim => unknown.
    """
    if not isinstance(review,dict):return None
    captured=timestamp(row["captured_at"]);kick=timestamp(row["kickoff_datetime_utc"])
    reviewed=timestamp(review.get("reviewed_at"))
    if (not reviewed or not captured or not kick or not captured<=reviewed<=now
        or now>=kick-timedelta(minutes=10) or not isinstance(review.get("reviewer"),str)
        or not review["reviewer"].strip() or review.get("match_id")!=row["match_id"]
        or review.get("research_identity")!=row["research_identity"]
        or timestamp(review.get("kickoff_datetime_utc"))!=kick
        or not isinstance(review.get("claims"),dict)):return None
    claims=review["claims"]; admitted={}
    for criterion in CONTEXT:
        claim=claims.get(criterion)
        if not isinstance(claim,dict):continue
        checked=timestamp(claim.get("checked_at")); source=claim.get("source_url")
        if (not checked or checked>reviewed or not valid_url(source)
            or not isinstance(claim.get("reason"),str) or not claim["reason"].strip()):continue
        value=claim.get("value"); details=claim.get("facts")
        if not isinstance(details,dict):continue
        # The strict category/strength is an explicit reviewed statement with
        # historical seasons and valuations; not inferred from current rank.
        if criterion=="favorite_structural_top":
            ranks=details.get("completed_seasons")
            year=str(row["research_identity"]["season"]).split("/")[0]
            try: expected={int(year)-i for i in (1,2,3)}
            except ValueError: continue
            if (value not in ("top1","top2") or not isinstance(ranks,list)
                or len(ranks)!=3 or any(not isinstance(s,dict) or not valid_url(s.get("source_url")) or
                    type(s.get("season_start")) is not int or type(s.get("rank")) is not int or
                    type(s.get("team_count")) is not int or not 1<=s["rank"]<=s["team_count"]
                    for s in ranks) or {s["season_start"] for s in ranks}!=expected):
                continue
        elif criterion=="relative_strength":
            values=details.get("market_values")
            if (value!="away_superior" or not isinstance(values,dict)
                or any(type(values.get(k)) not in (int,float) or not 0<values[k]<1e12 for k in ("away","home"))
                or not isinstance(values.get("currency"),str) or not values["currency"].strip()
                or not timestamp(values.get("as_of")) or timestamp(values["as_of"])>checked
                or checked-timestamp(values["as_of"])>timedelta(days=180)
                or not valid_url(values.get("source_url"))):continue
        elif criterion=="important_stakes":
            if (value not in DIRECTIONS or details.get("type") not in
                ("title","qualification","promotion","survival","important_position")
                or type(details.get("position")) is not int or details["position"]<1
                or type(details.get("points_gap")) is not int or not 0<=details["points_gap"]<=3):
                continue
        elif criterion=="immediate_stakes":
            if (value!="immediate" or details.get("round_consequence") is not True
                or kick-checked>timedelta(hours=72)):continue
        elif criterion=="favorite_scoring_capacity":
            if value!="documented" or details.get("team_id")!=row["research_identity"]["away_team_id"]:continue
        elif criterion=="outsider_offensive_behaviour":
            metrics=details.get("metrics")
            if (value!="documented" or details.get("team_id")!=row["research_identity"]["home_team_id"]
                or not isinstance(metrics,list) or len(metrics)<2
                or len({m.get("metric") for m in metrics if isinstance(m,dict)})!=len(metrics)
                or any(not isinstance(m,dict) or m.get("metric") not in
                    ("shots","shots_on_target","big_chances","corners","possession","xg")
                    or type(m.get("sample_matches")) is not int or m["sample_matches"]<2
                    or type(m.get("average")) not in (int,float) or not 0<=m["average"]<1e6
                    for m in metrics)):continue
        elif criterion=="outsider_goal_distribution":
            if value!="documented" or details.get("scoring_matches")!=row["checklist"]["evidence"]["home_matches_scored_last_five"]:continue
        admitted[criterion]=claim
    if set(admitted)!=set(CONTEXT):return None
    return {"reviewed_at":reviewed.isoformat(),"admitted_at":now.isoformat(),
            "reviewer":review["reviewer"],"direction":admitted["important_stakes"]["value"],
            "claims":admitted,"status":"fully_documented_review_not_independently_verified"}


def basic_stats(rows):
    n=len(rows);wins=sum(r["outcome"] for r in rows)
    if not n:return {"selected":0,"won":0,"lost":0,"hit_rate":None,"wilson_95":None}
    p=wins/n;z=1.96;den=1+z*z/n;c=(p+z*z/(2*n))/den;half=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return {"selected":n,"won":wins,"lost":n-wins,"hit_rate":round(100*p,2),
            "wilson_95":[round(100*(c-half),2),round(100*(c+half),2)]}


def history_rows(archive):
    groups,exclusions=clean_archive(archive,TEST_END); rows=[]
    for (league,season),games in groups.items():
        days=Counter((g["date"],t) for g in games for t in (g["home_team_id"],g["away_team_id"]))
        if max(days.values(),default=0)>1:
            exclusions["ambiguous_team_date_rows"]+=len(games);continue
        prior=[]
        for day,batch in groupby(sorted(games,key=lambda g:(g["date"],g["id"])),key=lambda g:g["date"]):
            batch=list(batch)
            if TRAIN_END<day<=TEST_END:
                hist=build_team_history(prior,{})
                for g in batch:
                    h,a=g["home_team_id"],g["away_team_id"]
                    home,away=hist["teams"].get(h),hist["teams"].get(a)
                    if not home or not away:continue
                    facts=factual_checklist(prior,h,a,day)
                    inputs=btts_inputs(home,away,hist["league_average_goals_per_team_match"])
                    if not facts or not inputs:continue
                    rows.append({"match_id":g["id"],"date":day,"league":league,"outcome":g["score_home"]>0 and g["score_away"]>0,
                                 "poisson":btts_probability(**inputs),"factual_pass":facts["passes"]})
            prior.extend(batch)
    return rows,dict(exclusions)


def historical_report(archive):
    rows,excluded=history_rows(archive)
    def scope(rs):
        return {"eligible_matches":len(rs),"leagues":len({r["league"] for r in rs}),
                "baseline":basic_stats(rs),"poisson":basic_stats([r for r in rs if r["poisson"]>=THRESHOLD]),
                "observable_checklist_only":basic_stats([r for r in rs if r["factual_pass"]]),
                "poisson_and_observable_checklist":basic_stats([r for r in rs if r["factual_pass"] and r["poisson"]>=THRESHOLD]),
                "strict_ldem":{"status":"not_evaluable_missing_historical_context","selected":None,"hit_rate":None},
                "strict_combined":{"status":"not_evaluable_missing_historical_context","selected":None,"hit_rate":None}}
    return {"protocol":VERSION,"from":"2026-11-01","through":TEST_END,"archive_rows":len(archive),
            "excluded":excluded,"scopes":{"all":scope(rows),"december":scope([r for r in rows if r["date"]>="2026-12-01"])},
            "notes":["Five observable checklist rules are NOT the complete LDEM method.",
                     "Historical context, sporting stakes, and offensive behaviour are not established in the score archive.",
                     "Matched cohort, no same-day/future features, descriptive Wilson intervals ignore repeated-team correlation.",
                     "No odds, no ROI, no production changes; no threshold tuning."]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path);parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();raw=json.loads(args.archive.read_text())
    report=historical_report(list(raw.values()) if isinstance(raw,dict) else raw)
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report["scopes"],indent=2))

if __name__=="__main__":
    main()
