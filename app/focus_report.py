"""Read-only view of the four independent, strict Academy cohorts."""
from .academy_report import load_prospective_v2, load_top_prospective_v2, load_d2_prospective

def cohort(method, division, envelope, report, *, reviewed_flag=False):
    status = envelope.get("status", "unavailable")
    if status not in ("ok", "stale") or not isinstance(report, dict):
        return dict(method=method, division=division, status="unavailable", stats=None, rows=[])
    rows = report.get("rows")
    stats = report.get("strict")
    if not isinstance(rows, list) or not isinstance(stats, dict):
        return dict(method=method, division=division, status="unavailable", stats=None, rows=[])
    if reviewed_flag:
        rows = [r for r in rows if isinstance(r, dict) and r.get("strict_reviewed") is True]
    if any(not isinstance(r,dict) or not all(isinstance(r.get(k),str) for k in ("match_id","league","home_team","away_team","kickoff_datetime_utc")) or r.get("outcome") is not None and type(r["outcome"]) is not bool for r in rows):
        return dict(method=method, division=division, status="unavailable", stats=None, rows=[])
    counts = dict(total=len(rows),won=sum(r.get("outcome") is True for r in rows),lost=sum(r.get("outcome") is False for r in rows),pending=sum(r.get("outcome") is None for r in rows))
    if any(stats.get(k)!=v for k,v in counts.items()):
        return dict(method=method, division=division, status="unavailable", stats=None, rows=[])
    decided=counts["won"]+counts["lost"]
    counts["hit_rate"]=counts["won"]/decided if decided else None
    if status=="ok" and envelope.get("queue_status")!="ok":
        status="stale"
    return dict(method=method, division=division,status=status,stats=counts,rows=rows)

def load_focus():
    top=load_top_prospective_v2(); ldem=load_prospective_v2(); d2=load_d2_prospective()
    methods=(d2.get("report") or {}).get("methods",{})
    return {"v3":load_v3(),"cohorts":[cohort("team_goal","D1",top,top.get("report")),
                       cohort("ldem","D1",ldem,ldem.get("report"),reviewed_flag=True),
                       cohort("team_goal","D2",d2,methods.get("team_goal")),
                       cohort("ldem","D2",d2,methods.get("ldem"))]}

V3_URL="https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/ldem-validation-results/academy-v3-report.json"
_v3_cache=(0.,None)

def v3_view(raw,now=None):
    from datetime import datetime,timezone,timedelta
    from .prospective_audit import timestamp
    now=now or datetime.now(timezone.utc)
    fallback={"status":"unavailable","cohorts":[],"queue":[]}
    if not isinstance(raw,dict) or raw.get("protocol")!="academy-v3-prospective" or raw.get("production_selections")!=0:return fallback
    try:
        updated=timestamp(raw["updated_at"]);scan=timestamp(raw["scan_generated_at"]);hist=timestamp(raw["history_generated_at"])
        fresh=bool(raw["status"]=="fresh" and updated and scan and hist and hist.date()==now.date()
                   and hist<=scan<=updated<=now and now-scan<=timedelta(minutes=45))
        rows=raw["rows"];queue=raw["queue"]
        if not isinstance(rows,list) or not isinstance(queue,list):return fallback
        groups=[]
        for method in ("team_goal","ldem"):
            for division in (1,2):
                r=[v for v in rows if v.get("method")==method and v.get("division")==division]
                if any(type(v.get("current_verified")) is not bool or not timestamp(v.get("admitted_at")) or
                       not timestamp(v.get("kickoff_datetime_utc")) or timestamp(v["admitted_at"])>=timestamp(v["kickoff_datetime_utc"])
                       for v in r):return fallback
                counts=dict(total=len(r),won=sum(v.get("outcome") is True for v in r),lost=sum(v.get("outcome") is False for v in r),pending=sum(v.get("outcome") is None for v in r))
                group=cohort(method,"D"+str(division),{"status":"ok" if fresh else "stale","queue_status":"ok" if fresh else "stale"},{"strict":counts,"rows":r})
                if group["status"]=="unavailable":return fallback
                groups.append(group)
        if sum(len(g["rows"]) for g in groups)!=len(rows):return fallback
        if any(not isinstance(v,dict) or v.get("method") not in ("team_goal","ldem") or v.get("division") not in (1,2)
               or not isinstance(v.get("missing"),list) or not timestamp(v.get("kickoff_datetime_utc"))
               or not all(isinstance(v.get(k),str) for k in ("home_team","away_team","league")) for v in queue):return fallback
        return {"status":"ok" if fresh else "stale","cohorts":groups,"queue":queue if fresh else [],"context_coverage":raw.get("context_coverage") if fresh else None,"review_triage":raw.get("review_triage") if fresh else None,"france_table_crosscheck":raw.get("france_table_crosscheck") if fresh else None}
    except (TypeError,KeyError,AttributeError,ValueError):
        return fallback

def load_v3():
    import time,httpx
    global _v3_cache
    tick=time.monotonic()
    if tick-_v3_cache[0]>60 or _v3_cache[1] is None:
        try:
            response=httpx.get(V3_URL,timeout=5.,headers={"Cache-Control":"no-cache"})
            response.raise_for_status();raw=response.json()
            if v3_view(raw)["status"]!="unavailable":_v3_cache=(tick,raw)
        except (httpx.HTTPError,ValueError,ImportError):pass
    return v3_view(_v3_cache[1])
