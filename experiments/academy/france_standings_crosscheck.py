"""Automatic, read-only Ligue 1 archive cross-check.

Flashscore is a dated human-reviewed reference, never scraped or refreshed
automatically here. The optional official API of football-data.org provides a
separate (non-LFP, possibly delayed) reference. Neither promotes an official
stake or selection, even when all rows agree.
"""
import json
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from app.prospective_audit import timestamp
from .complementary_v3 import NoRedirect

LEAGUE = "l_3FJFUl"
SOURCE = "https://api.football-data.org/v4/competitions/FL1/standings"
REFERENCE = Path(__file__).resolve().parents[2] / "docs/france-current-table-crosscheck-2026-12-27.json"
FIELDS = ("played", "wins", "draws", "losses", "goals_for", "goals_against", "goal_difference", "points", "administrative_delta")
API_FIELDS = ("playedGames", "won", "draw", "lost", "goalsFor", "goalsAgainst", "goalDifference", "points")
# Exact aliases only; do not guess newly promoted clubs or use fuzzy matches.
ALIASES = {
    "Paris Saint-Germain": ("Paris Saint-Germain FC", "Paris Saint-Germain", "PSG"),
    "Marseille": ("Olympique de Marseille", "Marseille", "OM"),
    "Paris FC": ("Paris FC",),
    "Lyon": ("Olympique Lyonnais", "Lyon", "OL"),
    "Monaco": ("AS Monaco FC", "AS Monaco", "Monaco"),
    "Rennes": ("Stade Rennais FC 1901", "Stade Rennais FC", "Stade Rennais", "Rennes"),
    "Lille": ("Lille OSC", "LOSC Lille", "Lille", "LOSC"),
    "Lorient": ("FC Lorient", "Lorient"),
    "Brest": ("Stade Brestois 29", "Brest"),
    "Lens": ("Racing Club de Lens", "RC Lens", "Lens"),
    "Nice": ("OGC Nice", "Nice"),
    "Toulouse": ("Toulouse FC", "Toulouse"),
    "Le Mans": ("Le Mans FC", "Le Mans"),
    "Troyes": ("Espérance Sportive Troyes Aube Champagne", "ES Troyes AC", "ESTAC Troyes", "Troyes"),
    "Strasbourg": ("RC Strasbourg Alsace", "RC Strasbourg", "Strasbourg"),
    "Auxerre": ("AJ Auxerre", "Auxerre"),
    "Angers": ("Angers SCO", "Angers"),
    "Le Havre": ("Le Havre AC", "Havre AC", "Le Havre"),
}

class ValidationFailure(ValueError):
    """Fixed internal validation reason, never an exception from third-party input."""


def require(condition, reason):
    if not condition:
        raise ValidationFailure(reason)

def validate(rows):
    require(isinstance(rows,list) and len(rows)==18, "incomplete_table")
    require(len({x["team_id"] for x in rows})==18, "duplicate_club")
    for x in rows:
        require(all(type(x.get(k)) is int for k in FIELDS), "non_integer_stat")
        require(0<=x["played"]<=34 and all(x[k]>=0 for k in FIELDS[:6]), "invalid_stat")
        require(x["wins"]+x["draws"]+x["losses"]==x["played"], "invalid_wdl")
        require(x["goals_for"]-x["goals_against"]==x["goal_difference"], "invalid_goal_difference")
        require(x["points"]==3*x["wins"]+x["draws"]+x["administrative_delta"], "invalid_points")
    require(sum(x["played"] for x in rows)%2==0 and sum(x["draws"] for x in rows)%2==0
        and sum(x["wins"]-x["losses"] for x in rows)==0
        and sum(x["goal_difference"] for x in rows)==0, "inconsistent_table_totals")
    return {x["team_id"]:x for x in rows}

def compare(archive, reference):
    a,b=validate(archive),validate(reference)
    require(set(a)==set(b),"roster_mismatch")
    differences=[]
    for tid, r in b.items():
        fields=[k for k in FIELDS if a[tid][k]!=r[k]]
        if "rank" in r and not a[tid]["rank_min"]<=r["rank"]<=a[tid]["rank_max"]:
            fields.append("rank")
        if fields:
            differences.append({"team_id":tid,"fields":fields,"archive":{k:([a[tid]["rank_min"],a[tid]["rank_max"]] if k=="rank" else a[tid][k]) for k in fields},
                                "reference":{k:r[k] for k in fields}})
    return {"matching_clubs":len(a)-len(differences),"differences":differences,
            "reference_ahead_clubs":[tid for tid,r in b.items() if r["played"]>a[tid]["played"]]}

def classify_differences(check, local, now):
    """Explain reviewed point deductions without changing either reference."""
    reviewed, unexplained = [], []
    adjustments = local.get("administrative_adjustments") or []
    for diff in check["differences"]:
        tid = diff["team_id"]
        matched = []
        if set(diff["fields"]) == {"points", "administrative_delta"}:
            delta = diff["archive"]["administrative_delta"]
            for item in adjustments:
                if not isinstance(item, dict):
                    continue
                try:
                    effective = date.fromisoformat(item["effective_date"])
                    reviewed_date = date.fromisoformat(item["reviewed_date"])
                except (KeyError, ValueError, TypeError):
                    continue
                if (item.get("league_id") == LEAGUE and item.get("season") == local["season"]
                        and item.get("team_id") == tid and item.get("status") == "effective"
                        and type(item.get("points_delta")) is int and item["points_delta"] == delta
                        and delta < 0 and diff["reference"]["administrative_delta"] == 0
                        and diff["archive"]["points"] - diff["reference"]["points"] == delta
                        and effective <= reviewed_date <= now.date()
                        and isinstance(item.get("sources"), list) and item["sources"]
                        and all(isinstance(url, str) and url.startswith("https://") for url in item["sources"])):
                    matched.append(item)
        if len(matched) == 1:
            diff["kind"] = "reviewed_deduction_not_reflected_by_api"
            reviewed.append(tid)
        else:
            diff["kind"] = "unexplained"
            unexplained.append(tid)
    return {"reviewed_administrative_only_clubs": reviewed,
            "unexplained_difference_clubs": unexplained}


def historical_reference(local, reference, now):
    require(reference["schema"]=="academy-manual-table-crosscheck-v1" and reference["league_id"]==LEAGUE,
            "invalid_reference")
    require(date.fromisoformat(reference["observed_date"])<=now.date(),"future_reference")
    if local["season"]!=reference["season"]:
        return {"status":"historical_season","admission_use":False}
    result=compare(local["standings"], reference["rows"])
    # The reference cannot be regarded as a live feed even when rows still agree.
    a=validate(local["standings"]);b=validate(reference["rows"])
    newer=any(a[t]["played"]>b[t]["played"] for t in a)
    status=("historical_reference_disagrees" if result["reference_ahead_clubs"] else
            "historical_reference_superseded" if newer else "historical_reference_agrees"
            if not result["differences"] else "historical_reference_disagrees")
    return {"status":status,"observed_date":reference["observed_date"],"source":reference["source"],
            "automatic_refresh":False,"admission_use":False,**result}

def fetch_api(token):
    request = Request(SOURCE, headers={"Accept":"application/json","X-Auth-Token":token,
                                       "User-Agent":"FootballAI-Scanner/1.0"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        require(response.geturl()==SOURCE and response.headers.get_content_type()=="application/json","unexpected_response")
        raw=response.read(500001)
        require(len(raw)<=500000,"oversized_response")
    return json.loads(raw)

def parse_api(payload,local,now):
    require(payload["competition"]["code"]=="FL1" and payload["competition"]["type"]=="LEAGUE","wrong_competition")
    season=payload["season"]
    start,end=map(date.fromisoformat,(season["startDate"],season["endDate"]))
    require(start<=now.date()<=end and local["season"]==f"{start.year}/{end.year}","wrong_season")
    totals=[x for x in payload["standings"] if x.get("type")=="TOTAL"]
    # Football-data may attach a nonempty label even to the unique regular-season
    # TOTAL of a LEAGUE. The label is not an identity: insist on the explicit
    # regular-season stage for labeled tables, never accept a GROUP_* subset,
    # and still require exact coverage of all 18 local team IDs.
    require(len(totals)==1,"ambiguous_total")
    total=totals[0]
    group,stage=total.get("group"),total.get("stage")
    require((group in (None,"") and stage in (None,"REGULAR_SEASON")) or
            (isinstance(group,str) and bool(group.strip()) and
             not group.strip().upper().startswith("GROUP_") and stage=="REGULAR_SEASON"),
            "ambiguous_total")
    a=validate(local["standings"])
    by_name={v["team_name"]:k for k,v in a.items()}
    require(len(by_name)==18,"duplicate_archive_names")
    rows=[]; api_ids=set()
    for r in totals[0]["table"]:
        team=r["team"]
        require(type(team.get("id")) is int and team["id"] not in api_ids,"duplicate_api_team")
        api_ids.add(team["id"])
        names={team.get("name"),team.get("shortName")}
        matches=[name for name in by_name if names.intersection(ALIASES.get(name,(name,)))]
        require(len(matches)==1,"unknown_or_ambiguous_club")
        vals={k:r[source] for k,source in zip(FIELDS[:-1],API_FIELDS)}
        require(all(type(x) is int for x in vals.values()),"non_integer_stat")
        vals["administrative_delta"]=vals["points"]-3*vals["wins"]-vals["draws"]
        require(type(r.get("position")) is int,"invalid_rank")
        rows.append({"team_id":by_name[matches[0]],"rank":r["position"],**vals})
    validate(rows)
    require([r["rank"] for r in rows]==list(range(1,19)) and
            [r["points"] for r in rows]==sorted((r["points"] for r in rows),reverse=True),"inconsistent_ranks")
    return rows

def enrich(report,now,token=None,fetch=fetch_api,reference=None,previous=None):
    # Reuse a single daily attempt, even if an intermediate report is stale.
    # This cache is diagnostic only; compare again against the current archive.
    day=now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()
    prior=(previous or {}).get("football_data_daily_cache") if isinstance(previous,dict) else None
    cached=False
    if isinstance(prior,dict) and prior.get("day")==day:
        try:
            observed=timestamp(prior.get("observed_at"))
            cached=bool(observed and observed<=now and observed.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()==day)
        except (ValueError,TypeError,AttributeError):
            pass
    if cached:
        report["football_data_daily_cache"]=prior
    if report.get("status")!="fresh":
        return report
    local=(report.get("current_standings") or {}).get("leagues",{}).get(LEAGUE)
    result={"official":False,"admission_use":False,"observed_at":now.isoformat(),
            "archive_status":"unavailable","independent_api":{"status":"not_configured","source":SOURCE}}
    report["france_table_crosscheck"]=result
    if not local:
        return report
    try:
        stamp=timestamp(report["current_standings"]["as_of"])
        require(stamp and stamp<=now and now-stamp<=timedelta(hours=24),"stale_archive")
        validate(local["standings"])
        result["archive_status"]="reconciled_internal_totals"
        source=reference if reference is not None else json.loads(REFERENCE.read_text())
        result["flashscore_reference"]=historical_reference(local,source,now)
    except (ValueError,TypeError,KeyError,AttributeError,OSError) as exc:
        # Never use a rejected table or a historical reference as current evidence.
        result["flashscore_reference"]={"status":"unavailable"}
    if result["archive_status"]!="reconciled_internal_totals" or not token:
        return report
    stage="cache" if cached else "fetch"
    observed_at=prior["observed_at"] if cached else now.isoformat()
    if not cached:
        report["football_data_daily_cache"]={"day":day,"observed_at":observed_at,
            "season":local["season"]}
    try:
        if cached:
            if prior.get("season")!=local["season"] or not isinstance(prior.get("rows"),list):
                result["independent_api"]={"status":"unavailable","source":SOURCE,"stage":"cache",
                    "reason":"daily_attempt_consumed","observed_at":observed_at,"cache_hit":True}
                return report
            rows=prior["rows"]
            require([r.get("rank") for r in rows]==list(range(1,19)) and
                    [r.get("points") for r in rows]==sorted((r["points"] for r in rows),reverse=True),
                    "inconsistent_ranks")
        else:
            payload=fetch(token)
            stage="parse"
            rows=parse_api(payload,local,now)
        stage="compare"
        check=compare(local["standings"],rows)
        check.update(classify_differences(check,local,now))
        if not cached:
            report["football_data_daily_cache"]["rows"]=rows
        result["independent_api"]={"status":"agrees" if not check["differences"] else "disagrees",
            "source":SOURCE,"observed_at":observed_at,"checked_at":now.isoformat(),"cache_hit":cached,"source_updated_at":None,
            "may_be_delayed":True,"official":False,"admission_use":False,**check}
        # A newer completed-match count means recent form may be stale. This is
        # only a block; the secondary source never supplies a replacement result.
        ahead=set(check["reference_ahead_clubs"])
        for row in report.get("rows",[]):
            ident=row.get("research_identity",{})
            if ident.get("league_id")==LEAGUE and ident.get("season")==local["season"] and ahead.intersection(
                    (ident.get("home_team_id"),ident.get("away_team_id"))):
                row["history_refresh_required"]=True
                row["missing"]=list(dict.fromkeys([*(row.get("missing") or []),"recent_history_refresh"]))
    except HTTPError as exc:
        # Keep raw exceptions, bodies and headers out of public reports.
        result["independent_api"]={"status":"unavailable","source":SOURCE,"stage":stage,
            "reason":{401:"authentication_failed",403:"access_denied",429:"rate_limited"}.get(exc.code,"http_error"),
            "http_status":exc.code}
    except ValidationFailure as exc:
        # Only the fixed literals raised by require() may enter the report.
        known={"incomplete_table","duplicate_club","non_integer_stat","invalid_stat","invalid_wdl",
            "invalid_goal_difference","invalid_points","inconsistent_table_totals","roster_mismatch",
            "unexpected_response","oversized_response","wrong_competition","wrong_season","ambiguous_total",
            "duplicate_archive_names","duplicate_api_team","unknown_or_ambiguous_club","invalid_rank","inconsistent_ranks"}
        reason=str(exc)
        result["independent_api"]={"status":"unavailable","source":SOURCE,"stage":stage,
            "reason":reason if reason in known else "validation_failed"}
    except (URLError,OSError,TimeoutError):
        result["independent_api"]={"status":"unavailable","source":SOURCE,"stage":stage,"reason":"network_error"}
    except (ValueError,TypeError,KeyError,AttributeError):
        result["independent_api"]={"status":"unavailable","source":SOURCE,"stage":stage,"reason":"invalid_payload"}
    return report
