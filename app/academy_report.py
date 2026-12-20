"""Public read-only Academy v2 research view; legacy v1 results kept separate."""
from datetime import datetime, timezone
from pathlib import Path
import json

REPORT = Path(__file__).resolve().parents[1] / "experiments" / "academy" / "report.json"
LOWER_TIER_REPORT = REPORT.with_name("lower_tier_report.json")


def corrected_review_queue(legacy, now=None):
    """Filter the v1 source's frozen *partial* candidates, not LDEM selections.
    The archived source is a subset (not a fresh scan); the final preceding match
    and contextual evidence must be rechecked before a fixture can qualify.
    """
    now=now or datetime.now(timezone.utc)
    if not isinstance(legacy,dict) or legacy.get("prospective_status")!="ok":
        return {"status":"unavailable","rows":[],"strict_validated":None}
    raw=legacy.get("prospective")
    if not isinstance(raw,dict) or raw.get("protocol")!="ldem-prospective-v1":
        return {"status":"unavailable","rows":[],"strict_validated":None}
    rows=[]
    for row in raw.get("upcoming_to_document",[]):
        try:
            if not isinstance(row,dict):continue
            kick=datetime.fromisoformat(row["kickoff_datetime_utc"].replace("Z","+00:00"))
            e=row["evidence"];last=e["away_last_match"]
            # Exact booleans and nonnegative integer scores; no truthiness of strings.
            def obs(r):
                return isinstance(r,list) and len(r)==4 and type(r[1]) is bool and all(type(v) is int and v>=0 for v in r[2:])
            aa,hh,h5=e["away_last_two_away"],e["home_last_two_home"],e["home_last_five"]
            if kick<=now or not obs(last) or last[1] is not True or last[2]>last[3]:continue
            if len(aa)!=2 or not all(obs(r) and r[1] is False and r[3]>0 for r in aa):continue
            if len(hh)!=2 or not all(obs(r) and r[1] is True and r[2]>0 for r in hh):continue
            if len(h5)!=5 or not all(obs(r) for r in h5):continue
            if sum(r[2] for r in h5)<7 or sum(r[2]>r[3] for r in h5)<=sum(r[2]<r[3] for r in h5):continue
            rows.append({k:row[k] for k in ("match_id","home_team","away_team","league","kickoff_datetime_utc")} |
                {"favorite_previous":last,"outsider_goals_last_five":sum(r[2] for r in h5),
                 "status":"partial_legacy_snapshot_only"})
        except (ValueError,TypeError,KeyError,AttributeError,IndexError):
            continue
    return {"status":"partial_archive_only","rows":sorted(rows,key=lambda r:r["kickoff_datetime_utc"]),
            "strict_validated":None,"source_updated_at":raw.get("updated_at"),
            "note":"Dossiers gelés du module précédent, filtrés par la checklist v2. Ni nouvelles sélections ni validation du contexte."}


def historical_report():
    report=json.loads(REPORT.read_text(encoding="utf-8"))
    if (report.get("schema")!="academy-v2" or report.get("mode")!="historical_proxy_only"
            or report.get("production_selections")!=0):
        raise ValueError("Invalid Academy research report")
    return report


def load_report():
    from .ldem_report import load_report as legacy_report
    r=historical_report()
    try:
        r["ldem_review_queue"]=corrected_review_queue(legacy_report())
    except (ImportError,ValueError,TypeError,KeyError,AttributeError):
        r["ldem_review_queue"]={"status":"unavailable","rows":[],"strict_validated":None}
    r["ldem_prospective_v2"]=load_prospective_v2()
    # Documentary facts, separate from algorithmic admission and results.
    from experiments.academy.structural_evidence import load_registry
    r["structural_documentation"]=load_registry()
    r["lower_tier_research"]=lower_tier_report()
    r["d2_prospective"]=load_d2_prospective()
    from experiments.academy.d2_documentary import load_registry as load_d2_documentary
    from experiments.academy.readiness import build as build_readiness
    r["d2_documentary"]=load_d2_documentary()
    r["top_prospective_v2"]=load_top_prospective_v2()
    r["validation_readiness"]=build_readiness(r["ldem_prospective_v2"],r["d2_prospective"],r["top_prospective_v2"])
    return r

def lower_tier_report():
    report=json.loads(LOWER_TIER_REPORT.read_text(encoding="utf-8"))
    if report.get("schema")!="academy-lower-tier-research-v1" or report.get("mode")!="descriptive_only" or report.get("production_selections")!=0 or report.get("strict_selections")!=0:
        raise ValueError("Invalid lower-tier descriptive research")
    return report

V2_URL="https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/ldem-validation-results/academy-v2-report.json"
_v2_cache=(0.,None)

def load_prospective_v2():
    import time
    import httpx
    global _v2_cache
    tick=time.monotonic()
    if tick-_v2_cache[0]>60 or _v2_cache[1] is None:
        try:
            response=httpx.get(V2_URL,timeout=5.,headers={"Cache-Control":"no-cache"})
            response.raise_for_status()
            raw=response.json()
            if isinstance(raw,dict) and raw.get("protocol")=="academy-ldem-prospective-v2" and all(
                isinstance(raw.get(k),dict) for k in ("baseline","factual","strict")) and isinstance(raw.get("rows"),list):
                _v2_cache=(tick,raw)
        except (httpx.HTTPError,ValueError,ImportError):
            pass
    raw=_v2_cache[1]
    if raw is None:return {"status":"unavailable","report":None}
    if not raw.get("updated_at"):return {"status":"waiting","report":raw}
    try:
        from datetime import timedelta
        updated=datetime.fromisoformat(raw["updated_at"].replace("Z","+00:00"))
        fresh=timedelta(0)<=datetime.now(timezone.utc)-updated<=timedelta(hours=2)
    except (ValueError,TypeError,AttributeError):fresh=False
    return {"status":"ok" if fresh else "stale","report":raw,
            "queue_status":review_queue_status(raw)}


def review_queue_status(raw,now=None):
    """A new report alone is not proof of fresh scanner data."""
    from datetime import timedelta
    now=now or datetime.now(timezone.utc)
    q=raw.get("review_queue")
    if not isinstance(q,dict) or q.get("status")!="fresh" or not all(isinstance(q.get(k),list) for k in ("rows","documented_exclusions")):
        return "unavailable"
    try:
        scan=datetime.fromisoformat(q["scan_generated_at"].replace("Z","+00:00"))
        history=datetime.fromisoformat(q["history_generated_at"].replace("Z","+00:00"))
        report=datetime.fromisoformat(raw["updated_at"].replace("Z","+00:00"))
        if history.date()!=now.date() or not history<=scan<=report<=now or now-scan>timedelta(minutes=45):
            return "stale"
    except (ValueError,TypeError,KeyError,AttributeError):
        return "unavailable"
    return "ok"


D2_URL="https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/ldem-validation-results/academy-d2-report.json"
_d2_cache=(0.,None)


def d2_report_status(raw, now=None):
    from datetime import timedelta
    from experiments.academy.promotion import PROTOCOL
    now=now or datetime.now(timezone.utc)
    if not isinstance(raw,dict) or raw.get('protocol')!=PROTOCOL or raw.get('production_selections')!=0:
        return {'status':'unavailable','queue_status':'unavailable','report':None}
    try:
        methods=raw['methods'];q=raw['review_queue'];updated=datetime.fromisoformat(raw['updated_at'].replace('Z','+00:00'))
        if any(not isinstance(methods[m]['strict'],dict) or not isinstance(methods[m]['rows'],list) or not isinstance(q['queue'][m],list) for m in ('ldem','team_goal')):
            raise ValueError('invalid report')
        fresh=timedelta(0)<=now-updated<=timedelta(hours=2)
        scan=datetime.fromisoformat(q['scan_generated_at'].replace('Z','+00:00'))
        hist=datetime.fromisoformat(q['history_generated_at'].replace('Z','+00:00'))
        qfresh=fresh and q['status']=='fresh' and hist.date()==now.date() and hist<=scan<=updated<=now and now-scan<=timedelta(minutes=45)
        return {'status':'ok' if fresh else 'stale','queue_status':'ok' if qfresh else 'stale','report':raw}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {'status':'unavailable','queue_status':'unavailable','report':None}


def load_d2_prospective():
    import time,httpx
    global _d2_cache
    tick=time.monotonic()
    if tick-_d2_cache[0]>60 or _d2_cache[1] is None:
        try:
            response=httpx.get(D2_URL,timeout=5.,headers={'Cache-Control':'no-cache'})
            response.raise_for_status();raw=response.json()
            if d2_report_status(raw)['report'] is not None:_d2_cache=(tick,raw)
        except (httpx.HTTPError,ValueError,ImportError):pass
    return d2_report_status(_d2_cache[1])


TOP_V2_URL="https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/ldem-validation-results/academy-top-v2-report.json"
_top_v2_cache=(0.,None)


def top_v2_report_status(raw, now=None):
    from datetime import timedelta
    from experiments.academy.team_goal_prospective import PROTOCOL
    now=now or datetime.now(timezone.utc)
    if not isinstance(raw,dict) or raw.get('protocol')!=PROTOCOL or raw.get('production_selections')!=0:
        return {'status':'unavailable','queue_status':'unavailable','report':None}
    try:
        q=raw['review_queue'];u=datetime.fromisoformat(raw['updated_at'].replace('Z','+00:00'))
        if not isinstance(raw['strict'],dict) or not isinstance(raw['rows'],list) or not isinstance(q['rows'],list):raise ValueError('invalid report')
        fresh=timedelta(0)<=now-u<=timedelta(hours=2)
        scan=datetime.fromisoformat(q['scan_generated_at'].replace('Z','+00:00'))
        hist=datetime.fromisoformat(q['history_generated_at'].replace('Z','+00:00'))
        qfresh=fresh and q['status']=='fresh' and hist.date()==now.date() and hist<=scan<=u<=now and now-scan<=timedelta(minutes=45)
        return {'status':'ok' if fresh else 'stale','queue_status':'ok' if qfresh else 'stale','report':raw}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {'status':'unavailable','queue_status':'unavailable','report':None}


def load_top_prospective_v2():
    import time,httpx
    global _top_v2_cache
    tick=time.monotonic()
    if tick-_top_v2_cache[0]>60 or _top_v2_cache[1] is None:
        try:
            response=httpx.get(TOP_V2_URL,timeout=5.,headers={'Cache-Control':'no-cache'})
            response.raise_for_status();raw=response.json()
            if top_v2_report_status(raw)['report'] is not None:_top_v2_cache=(tick,raw)
        except (httpx.HTTPError,ValueError,ImportError):pass
    return top_v2_report_status(_top_v2_cache[1])
