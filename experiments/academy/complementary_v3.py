"""Optional, traceable V3 evidence. Never gates a selection.
Only finished, verified league matches; no extrapolation from missing values.
"""
import json
import re
from collections import Counter, defaultdict
from datetime import timedelta
from math import isfinite
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler

from .protocol_v3 import METRICS, complementary
from app.prospective_audit import timestamp

DAILY_LIMIT, RUN_LIMIT = 48, 8
# Only optional metrics are deferred. Mandatory history and calendar checks
# keep their full horizon; cached optional evidence remains visible.
OPTIONAL_LOOKAHEAD_HOURS = 48
# Full verified historical statistics, unlike live standings, rarely change.
# Retain a bounded recheck for corrections even when the archive score is unchanged.
COMPLETE_STATS_CACHE_DAYS = 90
PARTIAL_STATS_CACHE_DAYS = 7
SCHEMA = "academy-v3-stats-cache-v1"
EVENT_FIELDS = ("first_half", "second_half", "both_halves", "trailed", "came_back")
IDENTITY = ("id", "date", "league_id", "season", "home_team_id", "away_team_id", "score_home", "score_away")
ALIASES = {"ballpossession": "possession", "possession": "possession", "totalshots": "shots",
           "shots": "shots", "shotsontarget": "shots_on_target", "corners": "corners",
           "cornerkicks": "corners", "expectedgoals": "xg", "xg": "xg"}


def event_facts(row, events, team):
    unknown = dict.fromkeys(EVENT_FIELDS)
    home, away = row["home_team_id"], row["away_team_id"]
    if team not in (home, away) or not isinstance(events, list):
        return unknown
    times = defaultdict(list)
    for e in events:
        if not isinstance(e, dict) or e.get("event_type") != "goal":
            return unknown
        m, a, t = e.get("minute"), e.get("minute_added", 0), e.get("team_id")
        if (type(m) is not int or not 1 <= m <= 90 or type(a) is not int or a < 0
            or (a and m not in (45, 90)) or t not in (home, away)):
            return unknown
        times[m, a].append(t)
    counts = Counter(t for ts in times.values() for t in ts)
    if (counts[home], counts[away]) != (row["score_home"], row["score_away"]):
        return unknown
    first = any(m <= 45 and team in ts for (m, _), ts in times.items())
    second = any(m > 45 and team in ts for (m, _), ts in times.items())
    result = dict(first_half=first, second_half=second, both_halves=first and second,
                  trailed=None, came_back=None)
    # Opposite-team goals at the same timestamp are not reliably ordered.
    if any(len(set(ts)) > 1 for ts in times.values()):
        return result
    balance = 0
    trailed = recovered = False
    for _, ts in sorted(times.items()):
        for t in ts:
            balance += 1 if t == team else -1
            trailed |= balance < 0
            recovered |= trailed and balance >= 0
    result.update(trailed=trailed, came_back=recovered)
    return result


def normalized_key(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def pair_value(raw, metric):
    if type(raw) not in (int, float, str):
        return None
    s = str(raw).strip()
    if metric == "possession":
        s = s.removesuffix("%").strip()
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", s):
        return None
    v = float(s.replace(",", "."))
    if not isfinite(v) or v < 0 or (metric == "possession" and v > 100):
        return None
    if metric not in ("possession", "xg") and not v.is_integer():
        return None
    return v


def entries(raw, key):
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    if isinstance(raw, dict):
        return [{key: k, **v} for k, v in raw.items() if isinstance(v, dict)]
    return []


def parse_stats(payload, row):
    data = payload
    for _ in range(5):
        if isinstance(data, dict) and isinstance(data.get("data"), dict):
            data = data["data"]
        else:
            break
    if not isinstance(data, dict):
        return {}
    if any(data.get(k) is not None and data[k] != row["id"] for k in ("match_id",)):
        return {}
    for side in ("home", "away"):
        team = data.get(side+"_team")
        ids = [v for v in (data.get(side+"_team_id"), team.get("id") if isinstance(team, dict) else None) if v is not None]
        if not ids or any(v != row[side+"_team_id"] for v in ids):
            return {}
    candidates = defaultdict(list)
    periods = [p for p in entries(data.get("periods"), "period")
               if normalized_key(p.get("period") or p.get("name")) in ("all", "fulltime", "fullmatch", "match")]
    if len(periods) != 1:
        return {}
    groups = periods[0].get("groups")
    if isinstance(groups, dict):
        groups = [{"items": v} if isinstance(v, list) else v for v in groups.values()]
    for group in entries(groups, "group_name"):
        for item in entries(group.get("items"), "key"):
            keys = {ALIASES.get(normalized_key(item.get(k))) for k in ("key", "title")} - {None}
            if len(keys) != 1:
                continue
            metric = keys.pop()
            pair = [pair_value(item.get(s), metric) for s in ("home", "away")]
            if None in pair or (metric == "possession" and abs(sum(pair)-100) > 1):
                candidates[metric].append(None)
            else:
                candidates[metric].append(pair)
    return {m: pairs[0] for m,pairs in candidates.items() if pairs[0] is not None and all(p == pairs[0] for p in pairs)}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_stats(match_id, api_key):
    if not re.fullmatch(r"m_[A-Za-z0-9]+", match_id):
        raise ValueError("Invalid match identifier")
    request = Request(f"https://api.pitchapi.dev/v1/matches/{match_id}/stats",
                      headers={"X-API-KEY": api_key, "Accept": "application/json"})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        return json.loads(response.read(2_000_000))


def identity(row):
    return {k: row[k] for k in IDENTITY}


def validated_cached_metrics(raw):
    """Only numeric, previously normalized valid metric pairs are reusable."""
    if not isinstance(raw,dict):
        return {}
    result={}
    for metric,pair in raw.items():
        if (metric not in METRICS or not isinstance(pair,list) or len(pair)!=2
                or any(type(v) not in (int,float) or pair_value(v,metric) is None for v in pair)):
            continue
        if metric=="possession" and abs(sum(pair)-100)>1:
            continue
        result[metric]=pair
    return result


def cache_reuse(prior, row, now):
    if not isinstance(prior,dict):
        return None
    stamp=timestamp(prior.get("fetched_at"))
    if not stamp or stamp>now or prior.get("identity")!=identity(row):
        return None
    metrics=validated_cached_metrics(prior.get("metrics"))
    if prior.get("status")=="available" and set(metrics)==set(METRICS):
        if now-stamp<timedelta(days=COMPLETE_STATS_CACHE_DAYS):
            return "complete"
    elif metrics and now-stamp<timedelta(days=PARTIAL_STATS_CACHE_DAYS):
        return "partial"
    if stamp.date()==now.date():
        return "same_day_attempt"
    return None


def collect(report, archive, state, now, api_key, fetch=fetch_stats):
    day = now.date().isoformat()
    if state is None:
        state = {"schema": SCHEMA, "day": day, "attempts": 0, "records": {}}
    if (state.get("schema") != SCHEMA or type(state.get("attempts")) is not int
        or not 0 <= state["attempts"] <= DAILY_LIMIT or not isinstance(state.get("records"), dict)
        or not isinstance(state.get("day"), str) or state["day"] > day):
        raise ValueError("Invalid persisted statistics budget")
    if state["day"] != day:
        state.update(day=day, attempts=0, stop_reason=None)
    records = state["records"]
    def priority(row):
        context = row.get("automatic_context") or {}
        official = context.get("official") or {}
        target = (row.get("structural_dossiers") or {}).get(row.get("side"), {})
        return (
            row.get("structural_admission") is not True,
            not (target.get("certified") is True),
            not bool(target.get("user_approved_level")),
            row.get("division") != 1,
            -sum(value is True for value in (context.get("fixture_check"),
                 (context.get("disparity") or {}).get("decision"),
                 official.get("fixture"), official.get("stake"))),
            len(row.get("missing") or []),
            row.get("kickoff_datetime_utc") or "",
        )
    # Optional metrics must not consume requests on unclassified targets or
    # documented/data holds. Their cached evidence is still rendered by enrich.
    from .admission_v3 import review_stage
    eligible_stages = {"certified_context_pending", "certified_opponent_pending", "approved_target_pending"}
    from collections import Counter
    skipped = Counter(review_stage(r) for r in report["rows"] if review_stage(r) not in eligible_stages)
    candidates = []
    deferred_time = Counter()
    deferred_context = Counter()
    for r in report["rows"]:
        if review_stage(r) not in eligible_stages:
            continue
        # A current, verified official context already showing insufficient
        # urgency makes optional requests wasteful. Reevaluate every run;
        # cached metrics and mandatory checks remain unaffected.
        official=(r.get("automatic_context") or {}).get("official") or {}
        diagnostic=official.get("stake_diagnostic") or {}
        if (official.get("fixture") is True and official.get("stake") is None
                and diagnostic.get("status")=="outside_approved_gap"):
            deferred_context["outside_approved_gap"] += 1
            continue
        kick = timestamp(r.get("kickoff_datetime_utc"))
        if not kick:
            deferred_time["missing_kickoff"] += 1
        elif kick <= now:
            deferred_time["already_started"] += 1
        elif kick > now + timedelta(hours=OPTIONAL_LOOKAHEAD_HOURS):
            deferred_time["outside_optional_window"] += 1
        else:
            candidates.append(r)
    candidates.sort(key=priority)
    ids = list(dict.fromkeys(i for r in candidates
                            for side in ("home", "away") for i in r["recent_match_ids"][side]))
    attempted = 0
    reused = Counter()
    stop = state.get("stop_reason")
    status = "missing_key" if not api_key else (stop or "ready")
    if api_key and not stop and report["status"] == "fresh":
        for i in ids:
            row = archive[i]
            prior = records.get(i, {})
            reason=cache_reuse(prior,row,now)
            if reason:
                reused[reason]+=1
                continue
            if attempted >= RUN_LIMIT or state["attempts"] >= DAILY_LIMIT:
                status = "daily_cap" if state["attempts"] >= DAILY_LIMIT else "run_cap"
                break
            attempted += 1
            state["attempts"] += 1
            record = {"identity": identity(row), "fetched_at": now.isoformat(), "metrics": {}, "status": "unavailable"}
            try:
                record["metrics"] = parse_stats(fetch(i, api_key), row)
                record["status"] = "available" if record["metrics"] else "no_verified_metrics"
            except HTTPError as exc:
                record["status"] = "http_" + str(exc.code)
                if exc.code in (401, 403, 429):
                    status = state["stop_reason"] = record["status"]
            except (URLError, TimeoutError, ValueError, OSError):
                record["status"] = "request_failed"
            records[i] = record
            if state.get("stop_reason"):
                break
    report["stats_collector"] = {"status": status, "attempted_this_run": attempted,
                                 "attempts_today_utc": state["attempts"], "daily_limit": DAILY_LIMIT,
                                 "per_run_limit": RUN_LIMIT, "source": "PitchAPI /matches/{id}/stats",
                                 "eligible_candidates": len(candidates), "deferred_by_stage": dict(skipped),
                                 "optional_lookahead_hours": OPTIONAL_LOOKAHEAD_HOURS,
                                 "complete_stats_cache_days": COMPLETE_STATS_CACHE_DAYS,
                                 "partial_stats_cache_days": PARTIAL_STATS_CACHE_DAYS,
                                 "cache_reused_this_run": dict(reused),
                                 "deferred_by_time": dict(deferred_time),
                                 "deferred_by_context": dict(deferred_context)}
    return state


def enrich(report, archive, events, state, now):
    records = state["records"]
    for row in report["rows"]:
        evidence = {}
        for role, ids in row["recent_match_ids"].items():
            team = row["research_identity"][role+"_team_id"]
            facts, pairs = [], {}
            for i in ids:
                match = archive[i]
                facts.append(event_facts(match, events.get(i), team))
                rec = records.get(i, {})
                stamp = timestamp(rec.get("fetched_at"))
                if not stamp or stamp > now or rec.get("identity") != identity(match):
                    continue
                metrics = validated_cached_metrics(rec.get("metrics"))
                pairs[i] = {m: p if team == match["home_team_id"] else p[::-1]
                            for m,p in metrics.items() if m in METRICS and isinstance(p, list) and len(p)==2}
            evidence[role] = {"match_ids": ids, "metrics": complementary(ids,pairs),
                "goal_events": {k: {"known_matches": sum(f[k] is not None for f in facts),
                                    "positive_matches": sum(f[k] is True for f in facts),
                                    "unknown_matches": 5-sum(f[k] is not None for f in facts)}
                                for k in EVENT_FIELDS}}
        row.update(complementary_status="descriptive_only", complementary=evidence)
    return report

