"""Strict same-day supplement for official standings only; no archive writes."""
import json
from datetime import timedelta
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from .complementary_v3 import NoRedirect
from app.prospective_audit import timestamp

LEAGUE = "l_1LMdEO"
PROVIDER_SOURCE = "https://api.pitchapi.dev/v1/leagues/l_1LMdEO/matches"
# Independently reviewed finished score. No synthetic provider match ID.
REVIEWED = ({"date":"2026-12-27", "season":"2026/2027", "home_team_id":"t_2UPrdj",
    "away_team_id":"t_2pkWY0", "home_name":"Heart of Midlothian", "away_name":"Hibernian",
    "score_home":1,"score_away":0,"observed_at":"2026-12-27T16:25:00+00:00",
    "sources":["https://spfl.co.uk/clubs/heart-of-midlothian/results",
        "https://www.skysports.com/football/hearts-vs-hibernian/report/5534482863300323232"]},)


def fetch_played(season,api_key):
    url=PROVIDER_SOURCE+"?"+urlencode({"season":season,"status":"played"})
    req=Request(url,headers={"X-API-KEY":api_key,"Accept":"application/json"})
    with build_opener(NoRedirect()).open(req,timeout=8) as response:
        raw=response.read(4_000_001)
        if len(raw)>4_000_000:raise ValueError("oversized_recent_results")
        return json.loads(raw)


def _rows(payload):
    for _ in range(5):
        if isinstance(payload,list):return payload
        if not isinstance(payload,dict):break
        present=[payload[k] for k in ("data","matches","items","results") if k in payload and isinstance(payload[k],(dict,list))]
        if len(present)!=1:break
        payload=present[0]
    raise ValueError("ambiguous_recent_results")


def _provider_results(payload,day,season,teams):
    rows=[]
    for raw in _rows(payload):
        if not isinstance(raw,dict):raise ValueError("invalid_result")
        if raw.get("date")!=day:continue
        if raw.get("status")!="finished":continue
        ids=[]
        for side in ("home","away"):
            nested=raw.get(side+"_team") or raw.get(side) or {}
            if not isinstance(nested,dict):raise ValueError("invalid_team")
            candidates=[x for x in (raw.get(side+"_team_id"),nested.get("id")) if x is not None]
            names=[x for x in (raw.get(side+"_team_name"),nested.get("name")) if x is not None]
            if not candidates or len(set(candidates))!=1 or candidates[0] not in teams or any(n!=teams[candidates[0]]["team_name"] for n in names):
                raise ValueError("recent_identity_mismatch")
            ids.append(candidates[0])
        identity=raw.get("id"); a,b=raw.get("score_home"),raw.get("score_away")
        league=raw.get("league") or {}
        if (not isinstance(league,dict) or any(x!=LEAGUE for x in (raw.get("league_id"),league.get("id")) if x is not None)
            or raw.get("season") not in (None,season) or not isinstance(identity,str) or not identity
            or ids[0]==ids[1] or any(type(v) is not int or v<0 for v in (a,b))):raise ValueError("invalid_finished_result")
        rows.append(dict(date=day,season=season,home_team_id=ids[0],away_team_id=ids[1],score_home=a,score_away=b,
                         provider_match_id=identity,sources=[PROVIDER_SOURCE]))
    if len({r["provider_match_id"] for r in rows})!=len(rows):raise ValueError("duplicate_result_id")
    return rows


def _apply(local,official,results,affected):
    # Exactly one new match for each club whose official played count rose.
    ids=[r[k] for r in results for k in ("home_team_id","away_team_id")]
    if len(ids)!=len(set(ids)) or set(ids)!=affected:return False
    reconstructed={i:{k:v[k] for k in ("played","goal_difference","points")} for i,v in local.items()}
    for r in results:
        h,a=r["home_team_id"],r["away_team_id"];gf,ga=r["score_home"],r["score_away"]
        for i,x,y in ((h,gf,ga),(a,ga,gf)):
            row=reconstructed[i];row["played"]+=1;row["goal_difference"]+=x-y;row["points"]+=3 if x>y else 1 if x==y else 0
    return all(all(row[k]==official[i][k] for k in row) for i,row in reconstructed.items())


def _fingerprint(local, official, day, season):
    fields=("played","goal_difference","points")
    values=[(i, [local[i][k] for k in fields], [official[i][k] for k in fields]) for i in sorted(local)]
    return sha256(json.dumps([day,season,values],separators=(",",":")).encode()).hexdigest()


def _cached_results(record, day, season, teams):
    rows=record.get("results")
    if not isinstance(rows,list) or not 1<=len(rows)<=6:
        return None
    ids=set()
    for r in rows:
        if not isinstance(r,dict):
            return None
        mid=r.get("provider_match_id")
        if (not isinstance(mid,str) or not mid or mid in ids
                or r.get("date")!=day or r.get("season")!=season
                or any(not isinstance(r.get(k),str) or r[k] not in teams for k in ("home_team_id","away_team_id"))
                or r["home_team_id"]==r["away_team_id"]
                or any(type(r.get(k)) is not int or r[k]<0 for k in ("score_home","score_away"))
                or r.get("sources")!=[PROVIDER_SOURCE]):
            return None
        ids.add(mid)
    return rows


def reconcile_recent(local,official,cache,table,now,fetch=None,api_key=None,*,previous=None,attempt=None,priority_since=None):
    """Only permit same-day additions which exactly explain the whole official table."""
    stamp=timestamp(table.get("as_of")); day=now.date().isoformat(); season=table.get("season")
    if not stamp or stamp.date()!=now.date() or stamp>now or set(local)!=set(official) or len(local)!=12:return None
    if any(type(r.get(k)) is not int for r in [*local.values(),*official.values()] for k in ("played","goal_difference","points")):return None
    affected={i for i in local if official[i]["played"]-local[i]["played"]==1}
    if not affected or any(official[i]["played"]-local[i]["played"] not in (0,1) for i in local):return None
    teams=cache.get("leagues",{}).get(LEAGUE,{}).get("teams",{})
    if set(teams)!=set(local):return None
    reviewed=[r for r in REVIEWED if r["date"]==day and r["season"]==season and timestamp(r["observed_at"])<=now
              and teams.get(r["home_team_id"],{}).get("team_name")==r["home_name"] and teams.get(r["away_team_id"],{}).get("team_name")==r["away_name"]]
    if reviewed and _apply(local,official,reviewed,affected):
        return dict(status="reconciled",scope="standings_only",source="independently_reviewed_final_result",results=reviewed,affected_team_ids=sorted(affected),checked_at=now.isoformat())
    # Identical same-day table differences should not download the full
    # season again on each scanner cycle. Never reuse raw provider bodies.
    signature=_fingerprint(local,official,day,season)
    if isinstance(previous,dict) and previous.get("fingerprint")==signature:
        observed=timestamp(previous.get("observed_at"))
        if observed and observed<=now and observed.date()==now.date():
            if previous.get("status")=="reconciled":
                results=_cached_results(previous,day,season,teams)
                if results and _apply(local,official,results,affected):
                    if attempt is not None:
                        attempt.update(fingerprint=signature,observed_at=observed.isoformat(),
                            status="reconciled",results=results,cache_hit=True)
                    return dict(status="reconciled",scope="standings_only",
                        source="PitchAPI finished scores crosschecked against SPFL",results=results,
                        affected_team_ids=sorted(affected),checked_at=observed.isoformat(),cache_hit=True)
            elif (previous.get("status")=="unreconciled" and now-observed<timedelta(hours=2)
                    and not (priority_since and observed<priority_since<=now)):
                if attempt is not None:
                    attempt.update(fingerprint=signature,observed_at=observed.isoformat(),
                        status="unreconciled",cache_hit=True)
                return None
    if not api_key or fetch is None:return None
    if attempt is not None:
        attempt.update(fingerprint=signature,observed_at=now.isoformat(),status="unreconciled",cache_hit=False)
    try:
        results=_provider_results(fetch(season,api_key),day,season,teams)
        if not _apply(local,official,results,affected):return None
    except (ValueError,TypeError,KeyError,AttributeError,OSError):return None
    if attempt is not None:
        attempt.update(status="reconciled",results=results)
    return dict(status="reconciled",scope="standings_only",source="PitchAPI finished scores crosschecked against SPFL",results=results,affected_team_ids=sorted(affected),checked_at=now.isoformat())
