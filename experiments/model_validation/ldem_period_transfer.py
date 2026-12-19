"""Exploratory transfer of reproducible LDEM form checks to period recurrence.

Not the BTTS checklist and not a production decision. Test the existing
double 75% directional cohort only; the strict context is still undocumented.
"""
import argparse,json
from collections import Counter,defaultdict
from itertools import groupby
from pathlib import Path
from experiments.model_validation.chronological import clean_archive,TEST_END,TRAIN_END
from experiments.model_validation.first_half_research import verified_flags
from experiments.model_validation.directional_recurrence import collect
from experiments.model_validation.ldem_research import basic_stats

def run(archive,events):
    groups,_=clean_archive(archive,TEST_END)
    x={}
    for market in ("first_half","late_goal"):
        rows,_=collect(archive,events,market)
        interested={(r["match_id"],r["team_id"]) for w in rows.values() for r in w if r["rules"]["opponent_concordance"]}
        features={}
        for _,games in groups.items():
            days=Counter((r["date"],t) for r in games for t in (r["home_team_id"],r["away_team_id"]))
            if max(days.values(),default=0)>1:continue
            verified,_,_=verified_flags(games,events)
            histories=defaultdict(list)
            for day,batch in groupby(sorted(games,key=lambda r:(r["date"],r["id"])),key=lambda r:r["date"]):
                batch=list(batch)
                for g in batch:
                    if not TRAIN_END<day<=TEST_END:continue
                    h,a=g["home_team_id"],g["away_team_id"]
                    for team,opp,venue in ((h,a,"home"),(a,h,"away")):
                        key=(g["id"],team)
                        if key not in interested:continue
                        ts,os=histories[team],histories[opp]
                        tv=[r for r in ts if r["venue"]==venue][-2:]
                        ov=[r for r in os if r["venue"]!=venue][-2:]
                        last=ts[-5:]
                        if len(last)<5 or min(len(tv),len(ov))<2 or any(r["scored"] is None for r in tv) or any(r["conceded"] is None for r in ov):
                            continue
                        features[key]=(sum(r["gf"]>r["ga"] for r in last)>sum(r["gf"]<r["ga"] for r in last)
                                     and sum(r["gf"] for r in last)>=7 and all(r["scored"] for r in tv) and all(r["conceded"] for r in ov))
                for g in batch:
                    known=g["id"] in verified
                    goal_teams={e["team_id"] for e in verified.get(g["id"],[]) if
                                (e["minute"]<=45 if market=="first_half" else e["minute"]>=75)}
                    h,a=g["home_team_id"],g["away_team_id"];hg,ag=g["score_home"],g["score_away"]
                    for team,opp,venue,gf,ga in ((h,a,"home",hg,ag),(a,h,"away",ag,hg)):
                        histories[team].append({"venue":venue,"gf":gf,"ga":ga,
                            "scored":team in goal_teams if known else None,"conceded":opp in goal_teams if known else None})
        x[market]={}
        for window,rs in rows.items():
            base=[r for r in rs if r["rules"]["opponent_concordance"]]
            known=[r for r in base if (r["match_id"],r["team_id"]) in features]
            linked=[r for r in known if features[(r["match_id"],r["team_id"])]]
            def summarize(s):
                unique={r["match_id"]:r["any_goal"] for r in s}
                return {"target_team":basic_stats([{"outcome":r["team_goal"]} for r in s]),
                        "any_period_goal":basic_stats([{"outcome":v} for v in unique.values()])}
            x[market][str(window)]={"base":summarize(base),"known_context_proxy":summarize(known),"transfer_rules":summarize(linked)}
    return {"protocol":"ldem-period-transfer-v1","historical_from":"2026-11-01","historical_through":TEST_END,
        "markets":x,"notes":["Adaptation only, NOT original LDEM for first half or 75+.",
            "All original directional >=75% attacker and opponent concession checks retained.",
            "Transfer requires target more wins than losses and >=7 total goals in last five championship matches, target scored period goal in both last relevant-venue fixtures and opponent conceded in both at its venue.",
            "Strict sporting/structural context remains unknown, no live or production changes."]}

def main():
    parser=argparse.ArgumentParser();parser.add_argument("archive",type=Path);parser.add_argument("events",type=Path);parser.add_argument("--out",type=Path,required=True)
    arg=parser.parse_args();arc=json.loads(arg.archive.read_text());events=json.loads(arg.events.read_text())
    out=run(list(arc.values()) if isinstance(arc,dict) else arc,events)
    arg.out.write_text(json.dumps(out,indent=2)+"\n")
    for market,ws in out["markets"].items():
        print(market,{w:(s["base"]["any_period_goal"],s["transfer_rules"]["any_period_goal"]) for w,s in ws.items()})
if __name__=="__main__":main()
