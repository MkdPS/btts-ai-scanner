"""Persist scanner picks once and settle them only from confirmed PitchAPI results."""
import json, os, sys
from datetime import datetime, timezone
import httpx

API=os.getenv("PITCHAPI_BASE_URL","https://api.pitchapi.dev/v1").rstrip("/")
KEY=os.getenv("PITCHAPI_API_KEY","")
TERMINAL={"finished","complete","completed","full_time","ft","ended","after_extra_time","after_penalties"}

def unwrap(obj):
    for _ in range(5):
        if isinstance(obj,dict):
            for k in ("data","match","result","response"):
                v=obj.get(k)
                if isinstance(v,dict):
                    obj=v; break
            else: return obj
        else: return {}
    return obj if isinstance(obj,dict) else {}

def first_number(obj, keys):
    if not isinstance(obj,dict): return None
    for k in keys:
        v=obj.get(k)
        if isinstance(v,(int,float)): return int(v)
        if isinstance(v,str) and v.isdigit(): return int(v)
    return None

def score_pair(match):
    candidates=[match,match.get("score"),match.get("scores"),match.get("result")]
    for c in candidates:
        if not isinstance(c,dict): continue
        h=first_number(c,("home","home_score","score_home","home_goals","localteam_score","local_score"))
        a=first_number(c,("away","away_score","score_away","away_goals","visitorteam_score","awayteam_score","visitor_score"))
        if h is not None and a is not None: return h,a
    return None

def events_list(payload):
    if isinstance(payload,list): return payload
    if isinstance(payload,dict):
        for k in ("events","data","result","results"):
            v=payload.get(k)
            if isinstance(v,list): return v
            if isinstance(v,dict):
                got=events_list(v)
                if got is not None: return got
    return None

def goal_minutes(payload):
    found=[]
    events=events_list(payload)
    if events is None: return None
    for ev in events:
        if not isinstance(ev,dict): continue
        typ=str(ev.get("type") or ev.get("event_type") or ev.get("name") or "").lower()
        if "goal" not in typ: continue
        if any(x in typ for x in ("disallow","cancel","var overturned")): continue
        raw=ev.get("minute",ev.get("time",ev.get("elapsed")))
        if isinstance(raw,dict): raw=raw.get("elapsed") or raw.get("minute")
        try: minute=int(str(raw).split("+")[0].strip())
        except (ValueError,TypeError): continue
        found.append(minute)
    return found

def outcome(entry, match, events):
    status=str(match.get("status") or match.get("state") or "").lower().replace(" ","_")
    if status not in TERMINAL and not any(x in status for x in ("finished","full_time","completed")):
        return None
    pair=score_pair(match)
    if pair is None: return None
    home,away=pair
    scanner=entry["scanner"]
    mins=goal_minutes(events)
    if scanner in ("First Half Goal","Late Goal") and mins is None: return None
    if scanner=="BTTS": won=home>0 and away>0
    elif scanner=="First Half Goal": won=any(0 <= m <= 45 for m in mins)
    elif scanner=="Late Goal":
        if entry.get("prediction_type")=="pre_match":
            # Pre-match picks cover the full 75th minute onward (75+ included).
            won=any(m>=75 for m in mins)
        else:
            # Live picks only count goals after the recorded selection minute.
            cutoff=max(75,int(entry.get("minute") or 75))
            won=any(m>cutoff for m in mins)
    else: return None
    return {"status":"won" if won else "lost","settled_at":datetime.now(timezone.utc).isoformat(),
            "final_score":{"home":home,"away":away},"goal_minutes":mins}

def main():
    scan=json.load(open(sys.argv[1],encoding="utf-8"))
    path=sys.argv[2]
    try: db=json.load(open(path,encoding="utf-8"))
    except (FileNotFoundError,json.JSONDecodeError): db={"version":1,"updated_at":None,"selections":[]}
    records=db.setdefault("selections",[])
    known={(str(x.get("match_id")),x.get("scanner")) for x in records}
    for item in scan.get("selections",[]):
        for scanner,res in (item.get("scanners") or {}).items():
            key=(str(item.get("match_id")),scanner)
            if key in known: continue
            records.append({"match_id":item.get("match_id"),"scanner":scanner,"league":item.get("league"),
                "home_team":item.get("home_team"),"away_team":item.get("away_team"),
                "kickoff_datetime_utc":item.get("kickoff_datetime_utc") or item.get("date"),
                "selected_at":scan.get("generated_at"),"score":res.get("score"),
                "unit":res.get("unit"),"prediction_type":res.get("prediction_type"),
                "minute":res.get("minute"),"threshold":res.get("threshold",75),"status":"pending"})
            known.add(key)
    if KEY:
        headers={"X-API-KEY":KEY,"Accept":"application/json"}
        with httpx.Client(timeout=20,headers=headers) as client:
            for entry in records:
                if entry.get("status")!="pending": continue
                mid=entry.get("match_id")
                if not mid: continue
                try:
                    mr=client.get(f"{API}/matches/{mid}")
                    er=client.get(f"{API}/matches/{mid}/events")
                    mr.raise_for_status(); er.raise_for_status()
                    match=unwrap(mr.json())
                    settled=outcome(entry,match,er.json())
                    if settled: entry.update(settled)
                except (httpx.HTTPError,ValueError):
                    continue
    db["updated_at"]=datetime.now(timezone.utc).isoformat()
    counts={}
    for name in ("BTTS","First Half Goal","Late Goal"):
        rows=[x for x in records if x.get("scanner")==name]
        won=sum(x.get("status")=="won" for x in rows)
        lost=sum(x.get("status")=="lost" for x in rows)
        pending=sum(x.get("status")=="pending" for x in rows)
        decided=won+lost
        counts[name]={"won":won,"lost":lost,"pending":pending,"decided":decided,
                      "success_rate":round(100*won/decided,2) if decided else None}
    db["summary"]=counts
    json.dump(db,open(path,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
if __name__=="__main__": main()
