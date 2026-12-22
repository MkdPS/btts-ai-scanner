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
    return {"cohorts":[cohort("team_goal","D1",top,top.get("report")),
                       cohort("ldem","D1",ldem,ldem.get("report"),reviewed_flag=True),
                       cohort("team_goal","D2",d2,methods.get("team_goal")),
                       cohort("ldem","D2",d2,methods.get("ldem"))]}
