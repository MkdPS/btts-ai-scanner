"""Append-only experimental cohorts and report, no new PitchAPI calls."""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import httpx
from app.team_goal_research import VERSION, PILOT_LEAGUES, scan_new, iso_timestamp
from app.team_goal_evidence import DIVISIONS, SOURCE, season_path, build_evidence, table
from app.team_goal_experiment import report, identity

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write(path,payload):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(data+"\n",encoding="utf-8")
    tmp.replace(path)

def evidence_key(row):
    return json.dumps([*identity(row),row["model_version"]],ensure_ascii=False,separators=(",",":"))

def source_files(seasons, client, historical_cache):
    """Fixed public source and static known division codes; no scraping."""
    files, errors, cache = {}, {}, dict(historical_cache)
    for season in sorted(seasons):
        year=int(season.split("/")[0])
        for div in DIVISIONS.values():
            for y in range(year-3,year+1):
                path=season_path(f"{y}/{y+1}",div)
                # Reuse completed seasons fetched already. Current is always refreshed.
                if y<year and path in cache:
                    files[path]=cache[path]
                    continue
                try:
                    resp=client.get(SOURCE+path)
                    resp.raise_for_status()
                    payload=resp.json()
                    if not isinstance(payload,dict) or not isinstance(payload.get("matches"),list):
                        raise ValueError("invalid dataset")
                    files[path]=payload
                    if y<year and table(payload,f'{year}-08-01',complete=True):cache[path]=payload
                except (httpx.HTTPError,ValueError) as exc:
                    errors[path]=type(exc).__name__
    return files,errors,cache

def validated_archive(archive, history, now):
    if not isinstance(archive,dict) or not isinstance(history.get("leagues"),dict):
        raise ValueError("archive or league metadata invalid")
    at=iso_timestamp(history.get("generated_at"))
    if not at or at>now or now-at>timedelta(hours=48):
        raise ValueError("historical cache missing or stale (>48h)")
    counts=Counter((r.get("league_id"),r.get("season")) for r in archive.values()
                   if isinstance(r,dict) and r.get("status")=="finished")
    allowed={}
    for lid in PILOT_LEAGUES:
        m=history["leagues"].get(lid,{})
        key=(lid,m.get("season"))
        n=m.get("matches_processed")
        if type(n) is int and n>0 and counts[key]==n:
            allowed[lid]=m["season"]
    rows=[r for r in archive.values() if isinstance(r,dict) and r.get("league_id") in allowed and r.get("season")==allowed[r["league_id"]]]
    return rows,allowed

def execute(*,seed,previous,reviews,archive,history,snapshot,pilot,now,files,source_errors=None,external_cache=None):
    if previous:
        if previous.get("version")!=VERSION or not isinstance(previous.get("observations"),list) or not isinstance(previous.get("evidence"),dict):
            raise ValueError("previous state invalid: refusing to overwrite")
        old=previous["observations"]
        seeded={identity(r):r for r in seed["observations"]}
        previous_rows={identity(r):r for r in old}
        if len(previous_rows)!=len(old) or any(previous_rows.get(k)!=v for k,v in seeded.items()):
            raise ValueError("immutable observations missing or altered")
    else:
        old=seed["observations"]
    observations=list(old)
    evidence=dict(previous.get("evidence",{})) if previous else {}
    old_by_key={identity(r):r for r in old}
    keys=set(old_by_key)
    schedule_conflicts=dict((previous or {}).get("schedule_conflicts",{}))
    diagnostics={}
    last_ok=previous.get("last_successful_run") if previous else None
    status="ok"
    try:
        if snapshot.get("status")!="ok" or snapshot.get("source")!="PitchAPI":
            raise ValueError("scanner snapshot not successful PitchAPI")
        rows,allowed=validated_archive(archive,history,now)
        if not allowed:raise ValueError("no coherent pilot league")
        new,diag,rejections,bridge=scan_new(rows,snapshot,now)
        additions=[r for r in new if identity(r) not in keys]
        for r in new:
            prior=old_by_key.get(identity(r))
            if prior and any(prior.get(k)!=r.get(k) for k in ("kickoff_utc","league_id","season","opponent_id","side")):
                schedule_conflicts[evidence_key(prior)]={"checked_at":now.isoformat(),"new_kickoff":r["kickoff_utc"],
                                                          "reason":"Identity or kickoff changed after freeze"}
        observations.extend(additions)
        diagnostics={"score":diag,"archive":rejections,"identity":bridge,"coherent_leagues":len(allowed),
                     "new_observations":len(additions),"already_frozen":len(new)-len(additions)}
        last_ok=now.isoformat()
        # Dated supplementary evidence may be added after the score capture, but never after kickoff.
        # Prior observations are never modified. The first conclusive cross-check remains frozen.
        for r in observations:
            ko=iso_timestamp(r["kickoff_utc"])
            k=evidence_key(r)
            existing=evidence.get(k)
            if not ko or ko<=now or not r["passes_score"] or (existing and existing.get("status") in ("concordant","conflict")):
                continue
            try:
                e=build_evidence(r,files,rows,now.date().isoformat())
            except (TypeError,ValueError,KeyError):
                e={"status":"unavailable","reason":"invalid_source_payload","historical_seasons":[]}
            evidence[k]=dict(e,checked_at=now.isoformat())
    except ValueError as exc:
        # Keep all old cohorts. Failed source is visible, not interpreted as zero fixtures.
        status="blocked"
        diagnostics={"reason":str(exc),"new_observations":0}
    state={"version":VERSION,"observations":observations,"evidence":evidence,
           "last_attempt":now.isoformat(),"last_successful_run":last_ok,"status":status,
           "diagnostics":diagnostics,"source_errors":source_errors or {},"schedule_conflicts":schedule_conflicts,
           "external_cache":external_cache if external_cache is not None else (previous or {}).get("external_cache",{})}
    # Attach frozen supplemental evidence to a REPORT view only, not the immutable original row.
    augmented=[dict(r,automatic_evidence=evidence.get(evidence_key(r)),schedule_conflict=schedule_conflicts.get(evidence_key(r))) for r in observations]
    result=report(dict(seed,observations=augmented),reviews,archive,pilot,now)
    result["automation"]={"status":status,"last_attempt":state["last_attempt"],"last_successful_run":last_ok,
                         "diagnostics":diagnostics,"source_errors":len(state["source_errors"]),
                         "external_files":len(files),"max_pilot_leagues":len(PILOT_LEAGUES),
                         "schedule_utc":"45 */3 * * *","source":"independent_workflow"}
    result["generated_at"]=now.isoformat()
    return state,result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--snapshot",required=True);p.add_argument("--state-dir",required=True)
    p.add_argument("--archive",default="data/matches_archive.json");p.add_argument("--history",default="data/history.json")
    p.add_argument("--offline-fixtures",help="Optional local mapping of OpenFootball path to data, for tests only")
    args=p.parse_args()
    folder=Path(args.state_dir);seedfolder=Path("data/team_goal_experiment")
    statepath=folder/"team_goal_state.json"
    previous=read(statepath) if statepath.exists() else None
    now=datetime.now(timezone.utc)
    seed=read(seedfolder/"cohort_2026-12-18.json");history=read(args.history);archive=read(args.archive);snap=read(args.snapshot)
    if args.offline_fixtures:
        files=read(args.offline_fixtures);errors={};cache={}
    else:
        # Fetch only relevant league seasons, with bounded timeouts. Source failure is explicit.
        seasons={m.get("season") for lid,m in history.get("leagues",{}).items() if lid in PILOT_LEAGUES and isinstance(m.get("season"),str)}
        with httpx.Client(timeout=5,follow_redirects=True,headers={"User-Agent":"Football-AI-Scanner research (public data)"}) as client:
            files,errors,cache=source_files(seasons,client,(previous or {}).get("external_cache",{}))
    state,result=execute(seed=seed,previous=previous,reviews=read(seedfolder/"context_reviews.json"),
                         archive=archive,history=history,snapshot=snap,pilot=read(seedfolder/"pilot.json"),
                         now=now,files=files,source_errors=errors,external_cache=cache)
    write(statepath,state);write(folder/"team_goal_report.json",result)
    print(json.dumps({"status":state["status"],"observations":result["observations"],"strict":result["strict"],
                      "diagnostics":state["diagnostics"],"source_errors":len(errors)},ensure_ascii=False))

if __name__=="__main__":
    main()
