"""Frozen comparative audit: no requests to external websites.

Source comparisons are independent only when a reviewer supplies a dated
match-specific URL and explicit observed fields; missing is never a match.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from datetime import date
from app.historical_stats import reconcile_goal_events

LEAGUES = ("l_3FJFUl","l_0275VP","l_4WFCIZ","l_1Isor4","l_0ALvwF",
           "l_0ErfuF","l_49KZaB","l_1LMdEO","l_1D8Xrl","l_4MPd7x")
START, END, SEED = "2026-11-01","2026-12-18","cross-source-audit-v1"
SOURCES = ("Flashscore","Sofascore","SoccerSTATS","FootyStats")
DOMAINS={"Flashscore":("flashscore.fr","flashscore.com"),"Sofascore":("sofascore.com",),"SoccerSTATS":("soccerstats.com",),"FootyStats":("footystats.org",)}
FIELDS=("final_score","btts","first_half_goal","late_goal_75plus","first_half_score","goal_timeline")

def stable_key(row):
    return hashlib.sha256(f"{SEED}:{row['id']}".encode()).hexdigest()

def select_cohort(archive):
    rows=list(archive.values()) if isinstance(archive,dict) else archive
    ids=Counter(r.get("id") for r in rows)
    cohort=[]
    for league in LEAGUES:
        eligible=[r for r in rows if r.get("league_id")==league and
          r.get("source_catalogue")=="PitchAPI /leagues" and r.get("status")=="finished" and
          START<=r.get("date","")<=END and ids[r.get("id")]==1 and
          r.get("home_team_id")!=r.get("away_team_id") and
          all(type(r.get(k)) is int and r[k]>=0 for k in ("score_home","score_away"))]
        if len(eligible)<10:raise ValueError(f"{league} has fewer than 10 suitable matches")
        cohort.extend(sorted(eligible,key=stable_key)[:10])
    return cohort

def reference(row,events):
    h,a=row["home_team_id"],row["away_team_id"]
    score=[row["score_home"],row["score_away"]]
    result={"final_score":score,"btts":min(score)>0,"first_half_goal":None,
            "late_goal_75plus":None,"first_half_score":None,"goal_timeline":None}
    raw=events.get(row["id"])
    if not isinstance(raw,list):return result,"missing"
    goals=[g for g in raw if isinstance(g,dict) and g.get("event_type")=="goal"]
    if (Counter(g.get("team_id") for g in goals)!=Counter({h:score[0],a:score[1]}) or
        any(type(g.get("minute")) is not int or not 1<=g["minute"]<=90 or
            type(g.get("minute_added",0)) is not int or g.get("minute_added",0)<0 or
            (g.get("minute_added",0)>0 and g["minute"] not in (45,90)) for g in goals)):
        return result,"inconsistent"
    timeline=sorted([[g["minute"],g.get("minute_added",0),"home" if g["team_id"]==h else "away"] for g in goals])
    result.update(goal_timeline=timeline,first_half_goal=any(g[0]<=45 for g in timeline),
      late_goal_75plus=any(g[0]>=75 for g in timeline),
      first_half_score=[sum(g[0]<=45 and g[2]==side for g in timeline) for side in ("home","away")])
    return result,"internally_consistent"

def freeze(archive,events):
    out=[]
    for row in select_cohort(archive):
        raw_values,status=reference(row,events)
        normalized=reconcile_goal_events(events.get(row["id"]),row["score_home"],row["score_away"],row["home_team_id"],row["away_team_id"])
        values,normalized_status=reference(row,{row["id"]:normalized})
        out.append({"match_id":row["id"],"league_id":row["league_id"],"league":row["league_name"],
            "country":row["country"],"season":row["season"],"date":row["date"],
            "home":row["home_team"]["name"],"away":row["away_team"]["name"],
            "home_team_id":row["home_team_id"],"away_team_id":row["away_team_id"],
            "pitchapi":values,"raw_pitchapi":raw_values,"event_consistency":status,"normalized_event_consistency":normalized_status})
    return {"protocol":SEED,"start":START,"end":END,"league_count":len(LEAGUES),
      "late_definition":"minute >= 75, including 90+; 45+ counts as first half",
      "matches":out}

def valid_evidence(row,source,record):
    if not isinstance(record,dict) or record.get("source")!=source or record.get("match_id")!=row["match_id"]:
        return False
    if any(record.get(k)!=row[k] for k in ("date","home","away","league_id")):return False
    try:
        p=urlparse(record["url"]); host=p.hostname or ""
        if p.scheme!="https" or not any(host==d or host.endswith("."+d) for d in DOMAINS[source]):return False
        if not record.get("reviewer") or date.fromisoformat(record["checked_on"])<date.fromisoformat(row["date"]):return False
    except (ValueError,TypeError,KeyError):return False
    return isinstance(record.get("observed"),dict)

def report(cohort,reviews):
    records=cohort["matches"]
    summary={"protocol":SEED,"sample_size":len(records),"internal_event_status":dict(Counter(r["event_consistency"] for r in records)),"normalized_event_status":dict(Counter(r["normalized_event_consistency"] for r in records)),"sources":{}}
    for source in SOURCES:
        counts={k:Counter() for k in FIELDS}; coverage=0
        for row in records:
            rec=reviews.get(row["match_id"],{}).get(source)
            if valid_evidence(row,source,rec):
                coverage+=1; observed=rec["observed"]
            else:observed={}
            for key in FIELDS:
                actual,external=row["pitchapi"].get(key),observed.get(key)
                if actual is None or external is None:counts[key]["missing"]+=1
                elif type(actual)!=type(external) or actual!=external:counts[key]["disagrees"]+=1
                else:counts[key]["agrees"]+=1
        summary["sources"][source]={"documented_matches":coverage,"fields":{k:dict(v) for k,v in counts.items()}}
    return summary

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True);p.add_argument("--events",required=True)
    p.add_argument("--cohort",required=True);p.add_argument("--report",required=True);p.add_argument("--reviews")
    args=p.parse_args()
    read=lambda path:json.loads(Path(path).read_text())
    cohort=freeze(read(args.archive),read(args.events))
    write=lambda path,value:Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")
    write(args.cohort,cohort);write(args.report,report(cohort,read(args.reviews) if args.reviews else {}))
