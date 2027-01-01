"""Free secondary calendar corroboration for the existing targeted queue.

This is not an official league calendar, sporting-stake proof or admission.
One date-bounded request per league/Paris day. Targeted requests come first;
the scheduled collector uses spare capacity to cover the eight existing
Football-data competitions, with at most two new requests per cycle.
A discrepancy report never creates a fixture or authorizes admission.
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
COVERAGE_DAILY_REQUESTS=len(SPECS)
MAX_NEW_PER_RUN=2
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


def utc_day(value):
    kick=timestamp(value)
    return kick.astimezone(timezone.utc).date() if kick else None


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
            # A SCHEDULED fixture confirms at most the date. Surface the
            # targeted manual check, never the official/verified stake.
            comparison=calendar_comparison(cards,priority["league_id"],priority["season"],scan_matches,now,roster)
            pending=[c for c in comparison.get("secondary_unconfirmed",[])
                     if c.get("primary_match_id")==priority["match_id"]
                     and c["reason"]=="scheduled_date_agreement_time_pending"
                     and all(c[k]==priority[k] for k in ("home_team_id","away_team_id"))]
            scan=[r for r in scan_matches if isinstance(r,dict) and r.get("match_id")==priority["match_id"]]
            if (len(pending)==len(scan)==1
                    and timestamp(scan[0].get("kickoff_datetime_utc"))==timestamp(priority["kickoff_datetime_utc"])):
                return {**base,"status":"candidate_not_confirmed",
                        "reason":"scheduled_date_agreement_time_pending",
                        "manual_time_confirmation_required":True,
                        "provider_match_id":pending[0]["provider_match_id"]}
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


def calendar_comparison(cards,league,season,scan_matches,now,roster):
    """Compare the two feeds within the seven-day horizon without inventing fixtures."""
    if not isinstance(scan_matches,list) or not isinstance(cards,list):
        return {"status":"unavailable"}
    end=now+timedelta(days=7)
    def future(v):
        kick=timestamp(v.get("kickoff_datetime_utc"))
        return kick is not None and now<kick<=end
    def key(v):
        return (v["home_team_id"],v["away_team_id"],timestamp(v["kickoff_datetime_utc"]))
    try:
        # Non-TIMED cards and duplicate pairs remain unconfirmed, not deleted.
        # SCHEDULED timestamps may be placeholders (including midnight).
        # Compare dates in UTC without treating them as precise kickoffs.
        def in_window(c):
            if c["status"]=="SCHEDULED":
                day=utc_day(c.get("kickoff_datetime_utc"))
                return day is not None and now.astimezone(timezone.utc).date()<=day<=end.astimezone(timezone.utc).date()
            return future(c)
        secondary=[c for c in cards if in_window(c)]
        if (len(cards)>80 or len({c["provider_match_id"] for c in cards})!=len(cards)
                or any(not {c["home_team_id"],c["away_team_id"]}<=roster
                    or c["home_team_id"]==c["away_team_id"] or not timestamp(c["kickoff_datetime_utc"])
                    or c["status"] not in STATUSES for c in cards)):
            return {"status":"unavailable"}
        primary=[]
        for r in scan_matches:
            ident=r.get("research_identity") or {}
            if ident.get("league_id")!=league or ident.get("season")!=season or not future(r):
                continue
            if (not {ident["home_team_id"],ident["away_team_id"]}<=roster
                    or ident["home_team_id"]==ident["away_team_id"]):
                return {"status":"unavailable"}
            primary.append({**ident,"match_id":r["match_id"],"kickoff_datetime_utc":r["kickoff_datetime_utc"],
                            "status":r.get("status"),"date_missing":r.get("date_missing_from_provider")})
        primary_pairs=Counter(key(r) for r in primary)
        secondary_pairs=Counter(key(c) for c in secondary)
        mids=Counter(r.get("match_id") for r in scan_matches if isinstance(r,dict))
        matched=set()
        source_unconfirmed=[]
        scheduled_date_matches=set()
        def daily_pair(v):
            return (*key(v)[:2],utc_day(v["kickoff_datetime_utc"]))
        primary_days=Counter(daily_pair(r) for r in primary)
        secondary_days=Counter(daily_pair(c) for c in secondary)
        for c in secondary:
            k=key(c)
            if (c["status"]=="TIMED" and primary_pairs[k]==secondary_pairs[k]==1):
                hit=next(r for r in primary if key(r)==k)
                if hit["status"]=="not_started" and hit["date_missing"] is False and mids[hit["match_id"]]==1:
                    matched.add(hit["match_id"])
                    continue
            reason="different_or_unconfirmed_kickoff" if any(key(r)[:2]==k[:2] for r in primary) else "not_in_primary_scan"
            detail={}
            d=daily_pair(c)
            if (c["status"]=="SCHEDULED" and primary_days[d]==secondary_days[d]==1):
                hit=next(r for r in primary if daily_pair(r)==d)
                if (hit["status"]=="not_started" and hit["date_missing"] is False
                        and hit["match_id"] and mids[hit["match_id"]]==1):
                    reason="scheduled_date_agreement_time_pending"
                    scheduled_date_matches.add(hit["match_id"])
                    detail["primary_match_id"]=hit["match_id"]
            source_unconfirmed.append({"provider_match_id":c["provider_match_id"],
                "home_team_id":c["home_team_id"],"away_team_id":c["away_team_id"],
                "kickoff_datetime_utc":c["kickoff_datetime_utc"],"status":c["status"],
                "reason":reason,**detail})
        primary_unconfirmed=sorted({r["match_id"] for r in primary if r["match_id"] not in matched})
        return {"status":"compared","primary_fixtures":len(primary),"secondary_fixtures":len(secondary),
                "exact_matches":len(matched),"scheduled_date_matches":len(scheduled_date_matches),
                "scheduled_date_match_ids":sorted(scheduled_date_matches),"primary_unconfirmed_match_ids":primary_unconfirmed,
                "secondary_unconfirmed":source_unconfirmed}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"status":"unavailable"}


def enrich(report,now,*,scan_matches=None,previous=None,token=None,fetch=None,coverage=False):
    records=current_cache(previous,now)
    report[CACHE_KEY]=records
    limit=COVERAGE_DAILY_REQUESTS if coverage else MAX_DAILY_REQUESTS
    diag={"admission_use":False,"official":False,"new_requests":0,"max_daily_requests":limit,"fixtures":[]}
    report["independent_calendar_research"]=diag
    if report.get("status")!="fresh":
        return report
    leagues=(report.get("current_standings") or {}).get("leagues",{})
    def collect(league, local):
        if league in records:
            return records[league]
        if (not token or len(records)>=limit or diag["new_requests"]>=MAX_NEW_PER_RUN
                or provider_blocked(report,now) or provider_blocked(previous,now)):
            return None
        spec=SPECS[league]
        source,start,end=query(spec,local["season"],now)
        record=dict(day=day_of(now),season=local["season"],observed_at=now.isoformat(),source=source,status="unavailable")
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
        if quota.get("X-RequestsAvailable")==0:
            record["rate_limited"]=True
        return record

    priorities=(report.get("stake_gap_research") or {}).get("calendar_priorities",{}).get("fixtures",[])
    for p in priorities:
        league=p["league_id"]; spec=SPECS.get(league)
        if not spec:
            continue
        local=leagues.get(league)
        if not local or local["season"]!=p["season"]:
            continue
        # Already complete official context should not spend a targeted request.
        related=[r for r in report.get("rows",[]) if r.get("match_id")==p["match_id"] and
                 any((r.get("method"),r.get("side"))==(c["method"],c["side"]) for c in p["candidates"])]
        if related and all(((r.get("automatic_context") or {}).get("official") or {}).get("stake_diagnostic",{}).get("status")
                           in ("verified","outside_approved_gap","crossing_not_proven","no_eligible_strategic_boundary") for r in related):
            continue
        base={"match_id":p["match_id"],"league_id":league,"season":p["season"],"admission_use":False,"official":False}
        record=collect(league,local)
        if record is None:
            diag["fixtures"].append({**base,"status":"not_requested","reason":"token_budget_or_rate_limit"})
            continue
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
    if coverage:
        # At most one background call per existing scanner cycle. Rotate the
        # starting point by Paris date to avoid favouring one league after an outage.
        ordered=list(SPECS)
        pivot=date.fromisoformat(day_of(now)).toordinal()%len(ordered)
        ordered=ordered[pivot:]+ordered[:pivot]
        for league in ordered:
            local=leagues.get(league)
            if league in records or not local:
                continue
            try:
                crosscheck.validate(local["standings"],SPECS[league].size)
            except (ValueError,TypeError,KeyError,AttributeError):
                continue
            collect(league,local)
            break
        audit={}
        for league,local in leagues.items():
            entry={"season":local.get("season"),"admission_use":False}
            record=records.get(league)
            if league not in SPECS:
                entry["status"]="independent_calendar_not_configured"
            elif not record:
                entry["status"]="awaiting_daily_collection"
            elif record.get("season")!=local.get("season") or record.get("status")!="collected":
                entry.update(status="unavailable",reason=record.get("reason","season_or_cache_unverified"),
                             observed_at=record.get("observed_at"))
            else:
                roster={r["team_id"] for r in local["standings"]}
                entry.update(calendar_comparison(record.get("cards"),league,local["season"],scan_matches,now,roster),
                             source=record["source"],observed_at=record["observed_at"])
            audit[league]=entry
        report["independent_calendar_coverage"]={"admission_use":False,"official":False,
            "max_new_per_cycle":MAX_NEW_PER_RUN,"daily_limit":limit,"attempted_today":len(records),
            "counts":dict(Counter(v["status"] for v in audit.values())),"leagues":audit}
    return report
