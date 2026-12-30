"""Read-only, bounded catalogue inventory. No subscription assumptions or admission."""
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from .provider_access_probe import NoRedirect, request_for, safe_quota, MAX_BYTES

# Only the independently reviewed D1 gaps plus the two priority D1 leagues.
TARGETS = {
    "Japan": ("J1 League", "J. League", "J League", "J1", "J-League Division 1"),
    "Brazil": ("Serie A", "Série A", "Brasileirao Serie A", "Campeonato Brasileiro Série A"),
    "Cyprus": ("First Division", "1. Division", "1st Division", "Cyta Championship"),
    "Wales": ("Premier League", "Cymru Premier", "Welsh Premier League"),
    "Morocco": ("Botola Pro", "Botola Pro 1", "Botola 1", "Botola Pro D1"),
    "Algeria": ("Ligue 1", "Ligue 1 Mobilis", "Division 1"),
    "Switzerland": ("Super League",),
    "Belgium": ("First Division A", "Pro League", "Jupiler Pro League"),
}
LABEL = re.compile(r"[\w .,&'’()/-]{1,100}",re.UNICODE)

def label(value,token):
    return value if isinstance(value,str) and LABEL.fullmatch(value) and (not token or token not in value) else None

def identifier(value,token):
    if type(value) is int and 0<value<10**10:
        return value
    if isinstance(value,str) and value.isascii() and value.isdecimal() and 0<len(value)<=10 and token not in value:
        return int(value) if int(value)>0 else None
    return None

def summarize(provider,payload,token):
    if provider=="apifootball":
        if isinstance(payload,dict) and ("error" in payload or "message" in payload):
            return {"status":"provider_error"}
        if not isinstance(payload,list) or not all(isinstance(row,dict) for row in payload):
            return {"status":"unexpected_payload"}
        observed={country:[] for country in TARGETS}
        for row in payload:
            country=label(row.get("country_name"),token)
            if country not in observed:
                continue
            name=label(row.get("league_name"),token)
            lid=identifier(row.get("league_id"),token)
            if name is None or lid is None:
                continue
            entry={"provider_league_id":lid,"name":name}
            season=label(row.get("league_season"),token)
            if season:
                entry["catalogue_season"]=season
            if entry not in observed[country]:
                observed[country].append(entry)
        matches={country:[r for r in rows if r["name"].casefold() in
                           {n.casefold() for n in TARGETS[country]}]
                 for country,rows in observed.items()}
        return {"status":"catalogue_only","catalogue_count":len(payload),"target_matches":matches,
                "unmatched_target_names":{c:sorted({r["name"] for r in rows})[:25]
                                          for c,rows in observed.items() if not matches[c]},
                "standings_access_verified":False,"statistics_access_verified":False}
    if not isinstance(payload,dict) or not isinstance(payload.get("data"),list):
        return {"status":"unexpected_payload"}
    rows=payload["data"]
    if not all(isinstance(row,dict) for row in rows):
        return {"status":"unexpected_payload"}
    leagues=[]
    for row in rows:
        lid=identifier(row.get("id"),token)
        name=label(row.get("name"),token)
        country=row.get("country") or {}
        country_name=label(country.get("name"),token) if isinstance(country,dict) else None
        if lid is None or name is None:
            continue
        entry={"provider_league_id":lid,"name":name,"country":country_name}
        season=row.get("currentseason") or row.get("currentSeason") or {}
        if isinstance(season,dict):
            entry["current_season_id"]=identifier(season.get("id"),token)
            entry["current_season_name"]=label(season.get("name"),token)
        leagues.append(entry)
    pag=payload.get("pagination") or {}
    return {"status":"catalogue_only","catalogue_count":len(rows),
            "has_more":pag.get("has_more") if isinstance(pag,dict) and type(pag.get("has_more")) is bool else None,
            "leagues":leagues,"standings_access_verified":False,"statistics_access_verified":False}

def probe(provider,token,opener=None):
    if not token or not token.strip():
        return {"status":"not_configured"}
    token=token.strip()
    try:
        if provider=="apifootball":
            req=request_for(provider,token)
        elif provider=="sportmonks":
            req=Request("https://api.sportmonks.com/v3/football/leagues?"+urlencode(
                {"api_token":token,"include":"country;currentSeason","per_page":50}),
                headers={"Accept":"application/json","User-Agent":"FootballAI-Scanner/1.0"})
        else:
            return {"status":"unsupported_provider"}
        with (opener or build_opener(NoRedirect())).open(req,timeout=15) as response:
            if response.geturl()!=req.full_url:
                return {"status":"redirect_rejected"}
            raw=response.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:
                return {"status":"oversized_response"}
            return {**summarize(provider,json.loads(raw),token),"http_status":response.status,
                    "quota":safe_quota(response.headers)}
    except HTTPError as exc:
        return {"status":{401:"authentication_failed",403:"access_denied",429:"rate_limited"}.get(exc.code,"http_error"),
                "http_status":exc.code,"quota":safe_quota(exc.headers or {})}
    except (URLError,OSError,TimeoutError):
        return {"status":"network_error"}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"status":"invalid_response"}

def main():
    report={"apifootball":probe("apifootball",os.environ.get("APIFOOTBALL_API_KEY")),
            "sportmonks":probe("sportmonks",os.environ.get("SPORTMONKS_API_TOKEN"))}
    print("PROVIDER_SCOPE "+json.dumps(report,ensure_ascii=True,sort_keys=True))
    return 0 if all(row["status"]=="catalogue_only" for row in report.values()) else 1

if __name__=="__main__":
    raise SystemExit(main())
