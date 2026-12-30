"""One-off standings capability check. Reports counts, never admits data."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from .provider_access_probe import NoRedirect, safe_quota, MAX_BYTES

# Exact IDs observed in the authenticated catalogue on 2026-12-30.
TARGETS=(
    ("apifootball","Belgium",63,None),
    ("apifootball","Switzerland",308,None),
    ("apifootball","Cyprus",130,None),
    ("sportmonks","Denmark",271,27897),
)

def numeric(value):
    return type(value) is int or (isinstance(value,str) and value.isascii()
                                  and value.lstrip("-").isdecimal() and len(value)<=10)

def summarize(provider,raw,lid,season):
    if provider=="apifootball":
        if isinstance(raw,dict) and ("error" in raw or "message" in raw):
            return {"status":"provider_error"}
        if not isinstance(raw,list) or not all(isinstance(r,dict) for r in raw):
            return {"status":"unexpected_payload"}
        if not raw:
            return {"status":"empty"}
        if not all(str(r.get("league_id"))==str(lid) and numeric(r.get("team_id")) for r in raw):
            return {"status":"identity_mismatch"}
        fields=("overall_league_position","overall_league_payed","overall_league_W","overall_league_D",
                "overall_league_L","overall_league_GF","overall_league_GA","overall_league_PTS")
        unique=len({int(r["team_id"]) for r in raw})
        complete=sum(all(numeric(r.get(k)) for k in fields) for r in raw)
        return {"status":"rows_received","rows":len(raw),"unique_teams":unique,
                "complete_numeric_rows":complete,"season_explicitly_verified":False}
    if not isinstance(raw,dict) or not isinstance(raw.get("data"),list):
        return {"status":"unexpected_payload"}
    rows=raw["data"]
    if not rows:
        return {"status":"empty"}
    if not all(isinstance(r,dict) and r.get("league_id")==lid and r.get("season_id")==season
               and numeric(r.get("participant_id")) for r in rows):
        return {"status":"identity_mismatch"}
    complete=sum(numeric(r.get("position")) and numeric(r.get("points")) for r in rows)
    return {"status":"rows_received","rows":len(rows),"unique_teams":len({int(r["participant_id"]) for r in rows}),
            "complete_points_rows":complete,"season_explicitly_verified":True,
            "rows_with_details":sum(isinstance(r.get("details"),list) and bool(r["details"]) for r in rows)}

def probe(provider,token,lid,season,opener=None):
    if not token or not token.strip():
        return {"status":"not_configured"}
    try:
        if provider=="apifootball":
            url="https://apiv3.apifootball.com/?"+urlencode({"action":"get_standings","league_id":lid,"APIkey":token})
        elif provider=="sportmonks":
            url=f"https://api.sportmonks.com/v3/football/standings/seasons/{season}?"+urlencode(
                {"api_token":token,"include":"details","per_page":50})
        else:
            return {"status":"unsupported_provider"}
        req=Request(url,headers={"Accept":"application/json","User-Agent":"FootballAI-Scanner/1.0"})
        with (opener or build_opener(NoRedirect())).open(req,timeout=12) as res:
            if res.geturl()!=req.full_url:
                return {"status":"redirect_rejected"}
            raw=res.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:
                return {"status":"oversized_response"}
            return {**summarize(provider,json.loads(raw),lid,season),"http_status":res.status,"quota":safe_quota(res.headers)}
    except HTTPError as exc:
        return {"status":{401:"authentication_failed",403:"access_denied",429:"rate_limited"}.get(exc.code,"http_error"),
                "http_status":exc.code,"quota":safe_quota(exc.headers or {})}
    except (URLError,OSError,TimeoutError):
        return {"status":"network_error"}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"status":"invalid_response"}

def main():
    report={}; blocked=set()
    for provider,country,lid,season in TARGETS:
        if provider in blocked:
            report[country]={"status":"provider_rate_limit"}
            continue
        key="APIFOOTBALL_API_KEY" if provider=="apifootball" else "SPORTMONKS_API_TOKEN"
        result=probe(provider,os.environ.get(key),lid,season)
        result["admission_use"]=False
        report[country]=result
        if result["status"] in ("rate_limited","authentication_failed") or result.get("quota",{}).get("X-RequestsAvailable")==0:
            blocked.add(provider)
    print("STANDINGS_SCOPE "+json.dumps(report,sort_keys=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
