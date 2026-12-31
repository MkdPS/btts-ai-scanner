"""Compact read-only trace of the existing factual gates.

Only exact provider fixture identities with unique IDs in the upcoming window
are exposed. Not a selection list; no extra sources or reconstructed flags.
"""
from datetime import timedelta
from app.prospective_audit import timestamp
from .protocol import status

IDENTITY=("league_id","season","home_team_id","away_team_id")


def record(row,duplicate_ids,now):
    if not isinstance(row,dict):
        return None
    mid=row.get("match_id")
    ident=row.get("research_identity")
    kick=timestamp(row.get("kickoff_datetime_utc"))
    if (not isinstance(mid,str) or not mid or duplicate_ids[mid]!=1 or not isinstance(ident,dict)
            or any(not isinstance(ident.get(k),str) or not ident[k] for k in IDENTITY)
            or ident["home_team_id"]==ident["away_team_id"]
            or not kick or not now+timedelta(minutes=10)<=kick<now+timedelta(days=7)):
        return None
    labels={k:row[k] if isinstance(row.get(k),str) and len(row[k])<=160 else None
            for k in ("league","home_team","away_team")}
    return dict(match_id=mid,research_identity={k:ident[k] for k in IDENTITY},
                kickoff_datetime_utc=kick.isoformat(),**labels,status="unverified",variants=[])


def mark(entry,reason):
    if entry is not None:
        entry["status"]=reason


def variant(method,side,flags):
    return dict(method=method,side=side,factual_status=status(flags),
                flags=dict(flags),failed=sorted(k for k,v in flags.items() if v is False),
                unknown=sorted(k for k,v in flags.items() if v is not True and v is not False),
                admission_use=False)


def form_summary(evidence):
    result={}
    for side in ("home","away"):
        windows={}
        for key in ("last_five","venue_last_five"):
            w=evidence[side][key]
            windows[key]={k:w[k] for k in ("sample_size","goals_for","goals_against",
                "scored_matches","conceded_matches","win","draw","loss")}
        games=evidence[side]["last_five"]["matches"]
        windows["last_match"]={k:games[-1][k] for k in (
            "match_id","date","venue","result","goals_for","goals_against")} if games else None
        result[side]=windows
    return result
