"""Read-only, isolated prospective research for one team to score >=1."""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse
import json
import math
import time
import httpx

DATA = Path(__file__).resolve().parents[1] / "data"
REPORT_URL = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/team-goal-results/team_goal_report.json"
_remote_cache = (0.0, None)

CRITERIA = {
    "fixture": "Calendrier officiel",
    "competition_format": "Championnat régulier",
    "three_completed_seasons": "Classements des trois saisons terminées",
    "market_values": "Valeurs estimées des deux effectifs",
    "current_level": "Niveau actuel des deux équipes",
    "relative_level": "Supériorité sportive documentée",
    "sporting_stakes": "Enjeu sportif concret",
    "urgency": "Enjeu immédiat",
    "stake_direction": "Enjeu à défendre ou à conquérir",
    "opponent_fit": "Attaque et adversaire compatibles",
}

def dt(v):
    try:
        x = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return x.astimezone(timezone.utc) if x.tzinfo else None
    except (AttributeError, TypeError, ValueError):
        return None

def source(v):
    try:
        u = urlparse(v)
        return u.scheme == "https" and bool(u.hostname) and not u.username
    except (TypeError, ValueError, AttributeError):
        return False

def number(v, minimum=0):
    return type(v) in (int, float) and math.isfinite(v) and v >= minimum

def rank(v):
    return (isinstance(v, dict) and type(v.get("rank")) is int
            and type(v.get("team_count")) is int
            and 1 <= v["rank"] <= v["team_count"]
            and bool(v.get("division")))

def before(v, limit):
    t = dt(v)
    return bool(t and t <= limit)

def claim_valid(key, claim, row, reviewed):
    if not isinstance(claim, dict):
        return False
    checked = dt(claim.get("checked_at"))
    if not (checked and checked <= reviewed and source(claim.get("source_url"))
            and isinstance(claim.get("reason"), str) and claim["reason"].strip()):
        return False
    value, facts = claim.get("value"), claim.get("facts", {})
    if not isinstance(facts, dict):
        return False
    if key == "fixture":
        return value == "confirmed" and dt(facts.get("kickoff_utc")) == dt(row["kickoff_utc"])
    if key == "competition_format":
        return value == "regular_league"
    if key == "three_completed_seasons":
        try:
            year = int(row["season"].split("/")[0])
            expected = {str(y) if "/" not in row["season"] else f"{y}/{y+1}" for y in range(year-3,year)}
            seasons = facts["seasons"]
            return value == "documented" and len(seasons) == 3 and {s["season"] for s in seasons} == expected and all(
                rank(s["target"]) and rank(s["opponent"]) and source(s["source_url"]) for s in seasons)
        except (KeyError, ValueError, TypeError, AttributeError):
            return False
    if key == "market_values":
        return (value == "documented" and number(facts.get("target"), 1)
                and number(facts.get("opponent"),1) and bool(facts.get("currency"))
                and before(facts.get("as_of"), checked)
                and checked-dt(facts["as_of"])<=timedelta(days=180))
    if key == "current_level":
        return (value == "documented" and before(facts.get("as_of"), checked)
                and checked-dt(facts["as_of"])<=timedelta(days=7)
                and all(rank(facts.get(t)) and type(facts[t].get("played")) is int
                        and facts[t]["played"] > 0 and number(facts[t].get("points"))
                        for t in ("target","opponent")))
    if key == "relative_level":
        return value == "target_superior"
    if key == "sporting_stakes":
        return value in ("title", "qualification", "promotion", "survival", "important_position")
    if key == "urgency":
        return (value == "immediate" and facts.get("round_consequence") is True
                and dt(row["kickoff_utc"])-checked<=timedelta(hours=72))
    if key == "stake_direction":
        return value in ("defend","gain")
    return key == "opponent_fit" and value == "compatible"

def verify_context(row, review, now):
    reviewed = dt(review.get("reviewed_at")) if review else None
    kickoff, observed = dt(row["kickoff_utc"]), dt(row["observed_at"])
    valid = {}
    if (reviewed and observed <= reviewed < kickoff and reviewed <= now
        and review.get("reviewer") and isinstance(review.get("claims"),dict)):
        for key in CRITERIA:
            c = review["claims"].get(key)
            if claim_valid(key, c, row, reviewed):
                valid[key] = c
    return valid

def identity(row):
    return row.get("match_id"),row.get("team_id")

def settlement(row, candidates, now):
    kickoff = dt(row["kickoff_utc"])
    if now.date() <= kickoff.date() or len(candidates) != 1:
        return "pending"
    m = candidates[0]
    side, other = ("home","away") if row["side"] == "home" else ("away","home")
    if (m.get("status") != "finished" or m.get("league_id") != row["league_id"]
        or m.get("season") != row["season"] or m.get("date") != kickoff.date().isoformat()
        or m.get(side+"_team_id") != row["team_id"] or m.get(other+"_team_id") != row["opponent_id"]
        or any(type(m.get("score_"+s)) is not int or m["score_"+s] < 0 for s in ("home","away"))):
        return "pending"
    return "won" if m["score_"+side] > 0 else "lost"

def metrics(rows):
    c = Counter(r["result"] for r in rows)
    resolved = c["won"]+c["lost"]
    interval=None
    if resolved:
        p=c["won"]/resolved; z=1.959963984540054; d=1+z*z/resolved
        center=(p+z*z/(2*resolved))/d
        half=z*math.sqrt(p*(1-p)/resolved+z*z/(4*resolved*resolved))/d
        interval=[round(100*(center-half),2),round(100*(center+half),2)]
    return dict(n=len(rows),won=c["won"],lost=c["lost"],pending=c["pending"],resolved=resolved,
                rate_pct=round(100*c["won"]/resolved,2) if resolved else None,
                wilson_95_nominal_pct=interval, sample_status="exploratory" if resolved<30 else "descriptive")

def report(cohort, reviews, archive, pilot, now=None):
    now = now or datetime.now(timezone.utc)
    records, by_id, reviewed = [], defaultdict(list), defaultdict(list)
    for m in (archive.values() if isinstance(archive, dict) else archive):
        if isinstance(m, dict):
            by_id[m.get("match_id") or m.get("id")].append(m)
    for r in reviews:
        reviewed[identity(r)].append(r)
    counts = Counter(identity(r) for r in cohort["observations"])
    rejected = 0
    for row in cohort["observations"]:
        key = identity(row)
        observed, kickoff = dt(row.get("observed_at")),dt(row.get("kickoff_utc"))
        if (counts[key] != 1 or not all(key) or not observed or not kickoff
            or not observed < kickoff or observed > now or row.get("production_selection") is not False
            or row.get("model_version") != cohort["version"] or row.get("side") not in ("home","away")
            or not number(row.get("score")) or row["score"] > 100
            or row.get("passes_score") is not (row["score"] >= 75)):
            rejected += 1
            continue
        review = reviewed[key][0] if len(reviewed[key]) == 1 else None
        valid = verify_context(row, review, now)
        missing = [k for k in CRITERIA if k not in valid]
        # Elo is for research prioritisation only: never equivalent to structural evidence.
        auto=row.get("automatic_evidence")
        auto_at=dt(auto.get("checked_at")) if isinstance(auto,dict) else None
        auto_valid=bool(auto_at and observed<=auto_at<kickoff and auto_at<=now)
        conflict=bool((auto_valid and auto.get("status")=="conflict") or row.get("schedule_conflict"))
        strict = row["passes_score"] and not missing and not conflict
        direction = valid.get("stake_direction",{}).get("value")
        records.append(dict(row, automatic_evidence=auto if auto_valid else None, strict_validated=strict, source_conflict=bool(conflict),
            priority=row["passes_score"] and row.get("relative_level_proxy") is True,
            direction=direction, missing_criteria=missing, documented_claims=valid,
            result="pending" if conflict else settlement(row,by_id[row["match_id"]],now)))
    records.sort(key=lambda r:(r["kickoff_utc"],r["match_id"],r["side"]))
    qualified = [r for r in records if r["strict_validated"]]
    groups = {side+"_"+direction: metrics([r for r in qualified if r["side"]==side and r["direction"]==direction])
              for side in ("home","away") for direction in ("defend","gain")}
    for key,group in groups.items():
        side,direction=key.split("_")
        documented=sum(r["side"]==side and r["direction"]==direction for r in records)
        group["documented_direction_n"]=documented
        group["validation_rate_pct"]=round(100*group["n"]/documented,2) if documented else None
    return dict(status="ok",mode="experimental",version=cohort["version"],observed_at=cohort["observed_at"],
                threshold=75,criteria=CRITERIA, pilot=pilot, observations=len(records), rejected=rejected,
                score_signals=metrics([r for r in records if r["passes_score"]]),
                priority=metrics([r for r in records if r["priority"]]),
                controls=metrics([r for r in records if not r["passes_score"]]),
                strict=metrics(qualified),groups=groups,
                fixture_confirmations=sum("fixture" in r["documented_claims"] for r in records),
                archive_available=bool(archive),records=records,production_selections=0,
                evidence_coverage={k:sum(k in r["documented_claims"] for r in records) for k in CRITERIA},
                automatic_evidence_counts=dict(Counter((r.get("automatic_evidence") or {}).get("status","not_checked") for r in records)),
                source_conflicts=sum(r["source_conflict"] for r in records))

def load_remote_report(now=None):
    """Read only our independent published research report. No production state."""
    global _remote_cache
    now=now or datetime.now(timezone.utc)
    cached_at,value=_remote_cache
    if value is not None and time.monotonic()-cached_at<60:
        return value
    try:
        response=httpx.get(REPORT_URL,timeout=5,follow_redirects=True)
        response.raise_for_status()
        value=response.json()
        generated=dt(value.get("generated_at"))
        if (value.get("status")!="ok" or value.get("mode")!="experimental"
            or value.get("production_selections")!=0 or value.get("threshold")!=75
            or not generated or generated>now or not isinstance(value.get("automation"),dict)
            or not isinstance(value.get("records"),list) or value.get("observations")!=len(value["records"])):
            return None
        if now-generated>timedelta(hours=6):
            value["automation"]["status"]="stale"
        _remote_cache=(time.monotonic(),value)
        return value
    except (httpx.HTTPError,ValueError,TypeError,AttributeError):
        return None

def load_report():
    remote=load_remote_report()
    if remote is not None:
        return remote
    folder = DATA / "team_goal_experiment"
    def read(path, fallback=None):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            if fallback is not None:
                return fallback
            raise
    try:
        initial=report(read(folder/"cohort_2026-12-18.json"),read(folder/"context_reviews.json"),
                      read(DATA/"matches_archive.json",{}),read(folder/"pilot.json"))
        initial["automation"]={"status":"initial_only","last_successful_run":None,
                               "diagnostics":{},"source_errors":None,"max_pilot_leagues":13}
        return initial
    except (OSError, ValueError, KeyError, TypeError):
        return {"status":"unavailable","mode":"experimental","production_selections":0}
