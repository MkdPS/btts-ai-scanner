"""Free secondary calendar corroboration for the existing targeted queue.

This is not an official league calendar, sporting-stake proof or admission.
One date-bounded request per league/Paris day, at most two new requests per
day across the eight already supported Football-data standings competitions.
"""
from collections import Counter
from datetime import date, timedelta, timezone
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
from app.prospective_audit import timestamp
from . import france_standings_crosscheck as crosscheck

SPECS={s.league:s for s in crosscheck.SPECS}
CACHE_KEY="football_data_calendar_daily_cache"
MAX_DAILY_REQUESTS=2
STATUSES={"SCHEDULED","TIMED","IN_PLAY","PAUSED","FINISHED","SUSPENDED","POSTPONED","CANCELLED","AWARDED"}


def day_of(now):
    return now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()


def current_cache(container,now):
    if not isinstance(container,dict):
        return {}
    raw=container.get(CACHE_KEY)
    if not isinstance(raw,dict):
        return {}
    result={}
    for league,v in raw.items():
        if league not in SPECS or not isinstance(v,dict) or v.get("day")!=day_of(now):
            continue
        stamp=timestamp(v.get("observed_at"))
        season=v.get("season")
        if (stamp and stamp<=now and day_of(stamp)==day_of(now)
                and isinstance(season,str) and len(season)==9
                and season[:4].isascii() and season[:4].isdigit() and season[4]=="/"
                and season[5:].isascii() and season[5:].isdigit()
                and v.get("status") in ("collected","unavailable")
                and v.get("source")==query(SPECS[league],season,stamp)[0]):
            result[league]=v
    return result


def provider_blocked(container,now):
    if not isinstance(container,dict):
        return False
    return any(isinstance(v,dict) and v.get("day")==day_of(now) and v.get("rate_limited") is True
               for v in [*(container.get(s.cache_key) for s in SPECS.values()),
                         *current_cache(container,now).values()])


def query(spec,season,now):
    start=now.astimezone(timezone.utc).date()
    end=start+timedelta(days=8)
    return ("https://api.football-data.org/v4/competitions/"+spec.code+"/matches?"
            +urlencode({"season":season.split("/")[0],"dateFrom":start.isoformat(),"dateTo":end.isoformat()}),
            start,end)


def parse(payload,local,spec,start,end):
    req=crosscheck.require
    comp=payload["competition"]
    req(comp["code"]==spec.code and comp["type"]=="LEAGUE","wrong_competition")
    season=local["season"]
    req(str(payload["filters"]["season"])==season.split("/")[0],"wrong_season")
    matches=payload["matches"]
    req(isinstance(matches,list) and type(payload["resultSet"]["count"]) is int
        and payload["resultSet"]["count"]==len(matches)<=80,"incomplete_calendar")
    roster=crosscheck.validate(local["standings"],spec.size)
    names={v["team_name"]:k for k,v in roster.items()}
    req(len(names)==spec.size,"duplicate_archive_names")
    mapping={}; reverse={}; ids=set(); cards=[]
    for m in matches:
        comp=m.get("competition",payload["competition"])
        req(comp["code"]==spec.code and comp["type"]=="LEAGUE","wrong_competition")
        first,last=map(date.fromisoformat,(m["season"]["startDate"],m["season"]["endDate"]))
        req(season==f"{first.year}/{last.year}","wrong_season")
        kick=timestamp(m["utcDate"])
        req(kick and start<=kick.astimezone(timezone.utc).date()<=end
            and first<=kick.astimezone(timezone.utc).date()<=last,"invalid_date")
        req(type(m["id"]) is int and m["id"]>0 and m["id"] not in ids
            and type(m["matchday"]) is int and 1<=m["matchday"]<=2*(spec.size-1)
            and m.get("stage")=="REGULAR_SEASON" and m.get("status") in STATUSES
            and (m.get("group") in (None,"") or (isinstance(m.get("group"),str)
                and not m["group"].strip().upper().startswith("GROUP_"))),"invalid_match")
        ids.add(m["id"])
        clubs=[]
        for side in ("homeTeam","awayTeam"):
            team=m[side]; pid=team["id"]
            req(type(pid) is int and pid>0,"invalid_team")
            aliases={team.get("name"),team.get("shortName")}
            hits=[v for n,v in names.items() if aliases.intersection(spec.aliases.get(n,(n,)))]
            req(len(hits)==1,"unknown_or_ambiguous_club")
            tid=hits[0]
            req(mapping.get(pid,tid)==tid and reverse.get(tid,pid)==pid,"ambiguous_team_mapping")
            mapping[pid]=tid; reverse[tid]=pid; clubs.append(tid)
        req(clubs[0]!=clubs[1],"invalid_team")
        cards.append(dict(provider_match_id=m["id"],matchday=m["matchday"],
            home_team_id=clubs[0],away_team_id=clubs[1],status=m["status"],kickoff_datetime_utc=kick.isoformat()))
    return cards


def agreed_cards(cards,priority,scan_matches,now,roster):
    """Match exact UTC kickoffs and independently identify direct rivals' round."""
    base={"admission_use":False,"stake_verified":False,"official":False}
    if not isinstance(cards,list) or not isinstance(scan_matches,list):
        return {**base,"status":"calendar_unavailable"}
    try:
        # Cached normalized cards are still rechecked against the current roster.
        if (len(cards)>80 or len({c["provider_match_id"] for c in cards})!=len(cards)
                or any(not {c["home_team_id"],c["away_team_id"]}<=roster
                    or c["home_team_id"]==c["away_team_id"] or not timestamp(c["kickoff_datetime_utc"])
                    or type(c["matchday"]) is not int or c["status"] not in STATUSES for c in cards)):
            return {**base,"status":"calendar_unavailable"}
        def same(c,r):
            ident=r.get("research_identity") or {}
            return (ident.get("league_id")==priority["league_id"] and ident.get("season")==priority["season"]
                and all(c[k]==ident.get(k) for k in ("home_team_id","away_team_id"))
                and timestamp(c["kickoff_datetime_utc"])==timestamp(r.get("kickoff_datetime_utc")))
        hits=[c for c in cards if all(c[k]==priority[k] for k in ("home_team_id","away_team_id"))
              and timestamp(c["kickoff_datetime_utc"])==timestamp(priority["kickoff_datetime_utc"])]
        if len(hits)!=1 or hits[0]["status"]!="TIMED":
            return {**base,"status":"candidate_not_confirmed"}
        target=hits[0]; round_cards=[c for c in cards if c["matchday"]==target["matchday"]]
        required=set(priority["direct_competitor_ids"])|{priority["home_team_id"],priority["away_team_id"]}
        if not required<=roster or not required:
            return {**base,"status":"calendar_unavailable"}
        counts=Counter(c[k] for c in round_cards for k in ("home_team_id","away_team_id"))
        mids=Counter(r.get("match_id") for r in scan_matches if isinstance(r,dict))
        covered=set(); matched=[]
        for c in round_cards:
            pair={c["home_team_id"],c["away_team_id"]}
            if (not pair&required or any(counts[i]!=1 for i in pair)
                    or c["status"]!="TIMED" or not now<timestamp(c["kickoff_datetime_utc"])<=now+timedelta(days=7)):
                continue
            rows=[r for r in scan_matches if isinstance(r,dict) and same(c,r)]
            if (len(rows)!=1 or not rows[0].get("match_id") or mids[rows[0]["match_id"]]!=1
                    or rows[0].get("status")!="not_started" or rows[0].get("date_missing_from_provider") is not False):
                continue
            if c is target and rows[0]["match_id"]!=priority["match_id"]:
                continue
            covered.update(pair&required)
            matched.append({"match_id":rows[0]["match_id"],**c})
        if not any(r["match_id"]==priority["match_id"] for r in matched):
            return {**base,"status":"candidate_not_confirmed"}
        return {**base,"status":"direct_competitor_calendars_agree" if covered==required else "partial_calendar_agreement",
                "matchday":target["matchday"],"matched_fixtures":matched,
                "covered_team_ids":sorted(covered),"unconfirmed_team_ids":sorted(required-covered)}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {**base,"status":"calendar_unavailable"}


def enrich(report,now,*,scan_matches=None,previous=None,token=None,fetch=None):
    records=current_cache(previous,now)
    report[CACHE_KEY]=records
    diag={"admission_use":False,"official":False,"new_requests":0,"max_daily_requests":MAX_DAILY_REQUESTS,"fixtures":[]}
    report["independent_calendar_research"]=diag
    if report.get("status")!="fresh":
        return report
    priorities=(report.get("stake_gap_research") or {}).get("calendar_priorities",{}).get("fixtures",[])
    for p in priorities:
        league=p["league_id"]; spec=SPECS.get(league)
        if not spec:
            continue
        local=(report.get("current_standings") or {}).get("leagues",{}).get(league)
        if not local or local["season"]!=p["season"]:
            continue
        # Already complete official context should not spend a secondary request.
        related=[r for r in report.get("rows",[]) if r.get("match_id")==p["match_id"] and
                 any((r.get("method"),r.get("side"))==(c["method"],c["side"]) for c in p["candidates"])]
        if related and all(((r.get("automatic_context") or {}).get("official") or {}).get("stake_diagnostic",{}).get("status")
                           in ("verified","outside_approved_gap","crossing_not_proven","no_eligible_strategic_boundary") for r in related):
            continue
        base={"match_id":p["match_id"],"league_id":league,"season":p["season"],"admission_use":False,"official":False}
        source,start,end=query(spec,p["season"],now)
        record=records.get(league)
        if record is None:
            if not token or len(records)>=MAX_DAILY_REQUESTS or provider_blocked(report,now) or provider_blocked(previous,now):
                diag["fixtures"].append({**base,"status":"not_requested","reason":"token_budget_or_rate_limit"})
                continue
            record=dict(day=day_of(now),season=p["season"],observed_at=now.isoformat(),source=source,status="unavailable")
            records[league]=record
            diag["new_requests"]+=1
            quota={}
            try:
                payload=(fetch or crosscheck.fetch_api)(token,source,quota)
                record.update(cards=parse(payload,local,spec,start,end),status="collected")
            except HTTPError as exc:
                quota.update(crosscheck.safe_quota(exc.headers or {}))
                record["reason"]="rate_limited" if exc.code==429 else "http_error"
                if exc.code==429:
                    record["rate_limited"]=True
            except (URLError,OSError,TimeoutError):
                record["reason"]="network_error"
            except (ValueError,TypeError,KeyError,AttributeError):
                record["reason"]="invalid_or_unverified_calendar"
            record["quota"]=quota
        if record.get("status")!="collected" or record.get("season")!=p["season"]:
            diag["fixtures"].append({**base,"status":"calendar_unavailable","source":record.get("source"),
                                     "observed_at":record["observed_at"],
                                     "reason":record.get("reason","season_or_cache_unverified")})
            continue
        roster={r["team_id"] for r in local["standings"]}
        evidence=agreed_cards(record["cards"],p,scan_matches,now,roster)
        from .independent_stake_projection import project
        projection=project(report,p,evidence,now)
        diag["fixtures"].append({**base,"source":record["source"],"observed_at":record["observed_at"],
                                 **evidence,"stake_projections":projection})
    return report
