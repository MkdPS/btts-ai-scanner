"""Public read-only Academy v2 research view; legacy v1 results kept separate."""
from datetime import datetime, timezone
from pathlib import Path
import json

REPORT = Path(__file__).resolve().parents[1] / "experiments" / "academy" / "report.json"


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
    r["ldem_review_queue"]=corrected_review_queue(legacy_report())
    return r
