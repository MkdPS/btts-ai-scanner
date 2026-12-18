"""Secondary open data for research only: do not infer official urgency/valuation."""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import re
import unicodedata

# Exact competition catalogue mapping. Only these regular domestic divisions.
DIVISIONS = {
 "l_4WFCIZ":"en.1", "l_4DWyTT":"en.2","l_0ahLw8":"en.3","l_1W6idJ":"en.4",
 "l_1Isor4":"de.1","l_3hvsne":"de.2","l_47077Y":"de.3",
 "l_0ErfuF":"es.1","l_3kyHLd":"es.2","l_3FJFUl":"fr.1","l_0275VP":"fr.2",
 "l_0ALvwF":"it.1","l_0jy5yE":"it.2",
}
SOURCE = "https://raw.githubusercontent.com/openfootball/football.json/master/"
# Deliberately narrow explicit aliases. Exact normalized names first; do not strip arbitrary tokens.
ALIASES = {"en.1":{"Arsenal":"Arsenal FC","Manchester United":"Manchester United FC"},
           "es.1":{"Barcelona":"FC Barcelona","Real Sociedad":"Real Sociedad"},
           "it.2":{"Palermo":"Palermo FC","Virtus Entella":"Virtus Entella"}}

def season_path(season, division):
    y=int(season.split("/")[0])
    return f"{y}-{str(y+1)[-2:]}/{division}.json"

def normal(name):
    if not isinstance(name,str): return ""
    return " ".join(unicodedata.normalize("NFC",name).casefold().split())

def exact_team(name, names, division):
    candidates={n for n in names if normal(n)==normal(name)}
    if not candidates:
        alias=ALIASES.get(division,{}).get(name)
        candidates={n for n in names if alias and normal(n)==normal(alias)}
    return next(iter(candidates)) if len(candidates)==1 else None

def valid_date(day):
    try:return date.fromisoformat(day).isoformat()==day
    except (TypeError,ValueError):return False

def table(payload, cutoff, complete=False):
    """Reconstruct points, NOT authoritative rank. Exclude same-day matches.
    Require all directed pairs exactly once for a completed season.
    No tie-break or sanction conjecture; tied points share rank range.
    """
    if not isinstance(payload,dict) or not isinstance(payload.get("matches"),list):
        return None
    names=set();seen=set();played=Counter();points=Counter();rows=[]
    for m in payload["matches"]:
        if not isinstance(m,dict):return None
        h,a,d=m.get("team1"),m.get("team2"),m.get("date")
        if not isinstance(h,str) or not isinstance(a,str) or h==a or not valid_date(d):return None
        names.update((h,a))
        if (h,a) in seen:return None
        seen.add((h,a))
        if d>=cutoff:
            if complete:return None
            continue
        score=(m.get("score") or {}).get("ft") if isinstance(m.get("score"),dict) else None
        if not isinstance(score,list) or len(score)!=2 or any(type(v) is not int or v<0 for v in score):return None
        g,b=score
        played[h]+=1;played[a]+=1
        points[h]+=3 if g>b else 1 if g==b else 0
        points[a]+=3 if b>g else 1 if g==b else 0
        rows.append((d,h,a,g,b))
    n=len(names)
    if n<4 or len({normal(x) for x in names})!=n:return None
    if complete and (len(seen)!=n*(n-1) or len(rows)!=len(seen)):return None
    ranking={}
    for team in sorted(names):
        p=points[team]
        lo=1+sum(points[t]>p for t in names)
        hi=sum(points[t]>=p for t in names)
        ranking[team]={"rank_min":lo,"rank_max":hi,"points":p,"played":played[team],"team_count":n}
    return ranking,rows,names

def source_record(path,payload):
    return {"source_url":SOURCE+path,"sha256":hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}

def local_table(row,archive,cutoff):
    """Descriptive points reconstructed from the available provider results, not an official table."""
    points,played=Counter(),Counter()
    for m in archive:
        if (m.get("league_id")!=row["league_id"] or m.get("season")!=row["season"]
            or m.get("status")!="finished" or not valid_date(m.get("date")) or m["date"]>=cutoff):
            continue
        h,a=m.get("home_team_id"),m.get("away_team_id")
        g,b=m.get("score_home"),m.get("score_away")
        if not h or not a or h==a or any(type(v) is not int or v<0 for v in (g,b)):continue
        played[h]+=1;played[a]+=1
        points[h]+=3 if g>b else 1 if g==b else 0
        points[a]+=3 if b>g else 1 if g==b else 0
    t,o=row["team_id"],row["opponent_id"]
    if not played[t] or not played[o]:return None
    def info(k):
        p=points[k]
        return dict(played=played[k],points=p,rank_min=1+sum(v>p for v in points.values()),
                    rank_max=sum(v>=p for v in points.values()),team_count=len(played))
    above=[v-points[t] for v in points.values() if v>points[t]]
    below=[points[t]-v for v in points.values() if v<points[t]]
    return dict(target=info(t),opponent=info(o),gap_above=min(above,default=None),
                gap_below=min(below,default=None),cutoff_exclusive=cutoff,
                source="PitchAPI archive; reconstructed points, not official classification")

def build_evidence(row, files, archive, cutoff):
    """Frozen factual comparisons only. Missing/conflict never becomes validation."""
    lid,season=row["league_id"],row["season"]
    div=DIVISIONS.get(lid)
    if not div:return {"status":"unavailable","reason":"unsupported_competition"}
    path=season_path(season,div);payload=files.get(path)
    result={"status":"unavailable","historical_seasons":[],"current":None,"fixture_check":"unavailable",
            "source_contents_verified_by_engine":False,"local_table":local_table(row,archive,cutoff)}
    current=table(payload,cutoff)
    if isinstance(payload,dict) and isinstance(payload.get("matches"),list):
        result["current_source"]=source_record(path,payload)
        names={m[k] for m in payload["matches"] if isinstance(m,dict) for k in ("team1","team2") if isinstance(m.get(k),str)}
        t=exact_team(row.get("team_name"),names,div);o=exact_team(row.get("opponent_name"),names,div)
        if t and o and t!=o:
            h,a=(t,o) if row["side"]=="home" else (o,t)
            pair=[m for m in payload["matches"] if isinstance(m,dict) and (m.get("team1"),m.get("team2"))==(h,a)]
            result["fixture_check"]="date_agrees" if len(pair)==1 and pair[0].get("date")==row["kickoff_utc"][:10] else "conflict"
            result["status"]="source_incomplete" if result["fixture_check"]=="date_agrees" else "conflict"
        else:
            result["status"]="identity_unmatched"
    if current:
        ranks,matches,names=current
        t=exact_team(row.get("team_name"),names,div);o=exact_team(row.get("opponent_name"),names,div)
        result["current_source"]=source_record(path,payload)
        if t and o and t!=o:
            h,a=(t,o) if row["side"]=="home" else (o,t)
            day=row["kickoff_utc"][:10]
            matches_pair=[m for m in payload["matches"] if (m.get("team1"),m.get("team2"))==(h,a)]
            result["fixture_check"]="date_agrees" if len(matches_pair)==1 and matches_pair[0]["date"]==day else "conflict"
            local=result["local_table"]
            target,opp=ranks[t],ranks[o]
            consistency=bool(local and all(local[k]["played"]==v["played"] and local[k]["points"]==v["points"] for k,v in (("target",target),("opponent",opp))))
            above=[v["points"]-target["points"] for k,v in ranks.items() if k!=t and v["points"]>target["points"]]
            below=[target["points"]-v["points"] for k,v in ranks.items() if k!=t and v["points"]<target["points"]]
            result["current"]={"target":target,"opponent":opp,"points_played_agree":consistency,
                               "gap_above":min(above,default=None),"gap_below":min(below,default=None),
                               "tied_points_teams":target["rank_max"]-target["rank_min"],
                               "cutoff_exclusive":cutoff}
            result["status"]="concordant" if consistency and result["fixture_check"]=="date_agrees" else "conflict"
        else:
            result["status"]="identity_unmatched"
    # Same division only; promotions/relegations require a documented mapping.
    year=int(season.split("/")[0])
    for y in range(year-3,year):
        p=season_path(f"{y}/{y+1}",div);d=files.get(p)
        tab=table(d,cutoff,complete=True)
        if not tab:continue
        ranks,_,names=tab
        t=exact_team(row.get("team_name"),names,div);o=exact_team(row.get("opponent_name"),names,div)
        if t and o and t!=o:
            result["historical_seasons"].append(dict(season=f"{y}/{y+1}",target=ranks[t],opponent=ranks[o],**source_record(p,d)))
    return result
