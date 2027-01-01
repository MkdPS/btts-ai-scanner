"""Fresh factual worklists, independently of legacy scores/selections.
No automatic structural certification or admission; review queues only.
"""
import argparse
import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.historical_stats import build_team_history
from app.prospective_audit import timestamp
from experiments.model_validation.chronological import clean_archive
from experiments.team_goal_a.backtest import Match
from .protocol import status
from .protocol_v3 import VERSION, top_facts, ldem_facts, TOP_CONTEXT, LDEM_CONTEXT


def form_evidence(rows, team, venue, cached):
    """Descriptive score ledger, never a qualitative decision."""
    chronological=sorted((r for r in rows if team in (r["home_team_id"],r["away_team_id"])),key=lambda r:r["date"])
    def record(r):
        home=team==r["home_team_id"]
        other=r["away_team_id" if home else "home_team_id"]
        gf,ga=(r["score_home"],r["score_away"]) if home else (r["score_away"],r["score_home"])
        name=cached.get(other,{}).get("team_name")
        return {"match_id":r["id"],"date":r["date"],"venue":"home" if home else "away",
                "opponent_id":other,"opponent_name":name if isinstance(name,str) and name else None,
                "goals_for":gf,"goals_against":ga,"result":"win" if gf>ga else "draw" if gf==ga else "loss"}
    def window(games):
        sample=[record(r) for r in games[-5:]]
        return {"matches":sample,"sample_size":len(sample),
                "goals_for":sum(r["goals_for"] for r in sample),"goals_against":sum(r["goals_against"] for r in sample),
                "scored_matches":sum(r["goals_for"]>0 for r in sample),"conceded_matches":sum(r["goals_against"]>0 for r in sample),
                **{k:sum(r["result"]==k for r in sample) for k in ("win","draw","loss")}}
    return {"last_five":window(chronological),
            "venue_last_five":window([r for r in chronological if (r["home_team_id"]==team)==(venue=="home")])}


def build(scan, archive, cache, scope, now):
    report = {"protocol": VERSION, "updated_at": now.isoformat(), "status": "unavailable",
              "production_selections": 0, "rows": [], "excluded": {},
              "counts": {f"{m}_D{d}": 0 for m in ("team_goal", "ldem") for d in (1, 2)}}
    start, generated, history_at = (timestamp(scan.get(k)) for k in
        ("scan_started_at", "generated_at", "history_generated_at"))
    if (scan.get("status") != "ok" or not all((start, generated, history_at))
        or not history_at <= start <= generated <= now or now-generated > timedelta(minutes=45)
        or history_at.date() != now.date() or timestamp(cache.get("generated_at")) != history_at):
        report["excluded"] = {"stale_or_mismatched_revision": 1}
        return report
    raw = scan.get("all_matches")
    if not isinstance(raw, list):
        return report
    report["status"] = "fresh"
    report.update(scan_generated_at=generated.isoformat(),history_generated_at=history_at.isoformat())
    eligible = {r["provider_id"]: r["division"] for r in scope["rows"]
                if r.get("status") == "provider_candidate_with_matches"
                and r.get("provider_id") and r.get("division") in (1, 2)}
    archived = list(archive.values()) if isinstance(archive, dict) else archive
    ids = {r.get("id") for r in archived if isinstance(r, dict)}
    groups, _ = clean_archive(archived, (start.date()-timedelta(days=1)).isoformat())
    # A same-day final score is deliberately outside the daily history cutoff.
    # Detect affected clubs across all covered leagues, even before an official
    # table is fetched. Do not silently use older form for either method.
    all_finished,_=clean_archive(archived,start.date().isoformat())
    same_day={}
    for group,games in all_finished.items():
        for g in games:
            if g["date"]==start.date().isoformat():
                for team in (g["home_team_id"],g["away_team_id"]):
                    same_day.setdefault((*group,team),[]).append(g["id"])
    duplicate_ids = Counter(r.get("match_id") for r in raw if isinstance(r, dict))
    excluded = Counter()
    from .factual_gate_audit import record, mark, variant, form_summary
    audit=[]
    verified = {}
    for r in raw:
        if not isinstance(r, dict):
            continue
        traced=record(r,duplicate_ids,now)
        if traced is not None:
            audit.append(traced)
        identity = r.get("research_identity") or {}
        league, season, home, away = (identity.get(k) for k in ("league_id", "season", "home_team_id", "away_team_id"))
        if league not in eligible:
            excluded["outside_approved_scope"] += 1
            mark(traced,"outside_approved_scope")
            continue
        if not all(isinstance(s, str) and s for s in (league, season, home, away)) or home == away:
            excluded["invalid_identity"] += 1
            mark(traced,"invalid_identity")
            continue
        kick = timestamp(r.get("kickoff_datetime_utc"))
        match_id = r.get("match_id")
        if (not isinstance(match_id, str) or duplicate_ids[match_id] != 1 or match_id in ids
            or not kick or not now+timedelta(minutes=10) <= kick < now+timedelta(days=7)
            or r.get("status") != "not_started" or r.get("date_missing_from_provider") is not False):
            excluded["invalid_or_non_prematch"] += 1
            mark(traced,"invalid_or_non_prematch")
            continue
        group = (league, season)
        if group not in verified:
            rows = groups.get(group, [])
            lc = cache.get("leagues", {}).get(league, {})
            days = Counter((g["date"], t) for g in rows for t in (g["home_team_id"], g["away_team_id"]))
            if (lc.get("league_id") != league or lc.get("season") != season
                or len(rows) < 30 or lc.get("matches_processed") != len(rows)
                or any(n != 1 for n in days.values())):
                verified[group] = None
            else:
                verified[group] = (rows, build_team_history(rows, {})["teams"], lc.get("teams", {}))
        data = verified[group]
        if data is None:
            excluded["archive_cache_mismatch"] += 1
            mark(traced,"archive_cache_mismatch")
            continue
        rows, computed, cached = data
        # The scan and archived league history must agree with the cache for both clubs.
        def compare(team):
            a, b = computed.get(team), cached.get(team)
            if not isinstance(a, dict) or not isinstance(b, dict):
                return False
            keys = ("matches", "goals_scored_per_match", "goals_conceded_per_match")
            return all(a.get(k) == b.get(k) for k in keys) and all(
                all(a.get(v, {}).get(k) == b.get(v, {}).get(k) for k in keys) for v in ("home", "away"))
        sample = r.get("history_sample") or {}
        if (not compare(home) or not compare(away) or any(
            sample.get(k) != val for k, val in {
                "home_team_matches": cached[home]["matches"], "away_team_matches": cached[away]["matches"],
                "home_venue_matches": cached[home]["home"]["matches"], "away_venue_matches": cached[away]["away"]["matches"],
            }.items())):
            excluded["team_history_mismatch"] += 1
            mark(traced,"team_history_mismatch")
            continue
        def history(team):
            return [Match(g["date"], g["home_team_id"], g["away_team_id"], (g["score_home"], g["score_away"]), None)
                    for g in rows if team in (g["home_team_id"], g["away_team_id"])]
        h, a = history(home), history(away)
        recent = {role: [g["id"] for g in sorted(rows, key=lambda x:x["date"])
                         if team in (g["home_team_id"], g["away_team_id"])][-5:]
                  for role,team in (("home",home),("away",away))}
        evidence={"source":"PitchAPI /leagues","cutoff_date":(start.date()-timedelta(days=1)).isoformat(),
                  "home":form_evidence(rows,home,"home",cached),"away":form_evidence(rows,away,"away",cached)}
        today_ids=sorted(set(same_day.get((*group,home),[])+same_day.get((*group,away),[])))
        if traced is not None:
            traced.update(status="evaluated",division=eligible[league],history_refresh_required=bool(today_ids),
                          form_summary=form_summary(evidence))
        fixture = Match(kick.date().isoformat(), home, away, (0, 0), None)
        for method, side, flags in (
            ("team_goal", "home", top_facts(fixture, home, h, a)),
            ("team_goal", "away", top_facts(fixture, away, a, h)),
            ("ldem", "away", ldem_facts(fixture, h, a)),
        ):
            factual = status(flags)
            if traced is not None:
                traced["variants"].append(variant(method,side,flags))
            if factual != "passed":
                excluded[f"{method}_facts_{factual}"] += 1
                continue
            division = eligible[league]
            report["counts"][f"{method}_D{division}"] += 1
            report["rows"].append({k: r.get(k) for k in ("match_id", "league", "home_team", "away_team", "kickoff_datetime_utc", "research_identity")} |
                                  {"method": method, "side": side, "division": division, "flags": flags,
                                   "status": "factual_pass_context_not_certified",
                                   "missing": ["approved_structural_levels", "league_fixture_verification", *(LDEM_CONTEXT if method == "ldem" else TOP_CONTEXT)],
                                   "recent_match_ids": recent, "history_evidence": evidence,
                                   "history_refresh_required":bool(today_ids),"same_day_archived_ids":today_ids,
                                   "complementary_status": "not_collected"})
            if today_ids:
                report["rows"][-1]["missing"].append("recent_history_refresh")
    from . import current_standings
    report["current_standings"] = current_standings.build(archive, cache, scope, now)
    for row in report["rows"]:
        row["current_points"] = current_standings.fixture_context(report["current_standings"], row)
    report["excluded"] = dict(excluded)
    report["factual_audit"]={"schema":"academy-v3-factual-audit-v1","admission_use":False,
        "scope":"unique_identified_upcoming_fixtures","traceable_fixtures":len(audit),
        "fixtures":sorted(audit,key=lambda v:(v["kickoff_datetime_utc"],v["match_id"]))}
    report["rows"].sort(key=lambda r: (r["kickoff_datetime_utc"], r["match_id"], r["method"], r["side"]))
    return report


def main():
    parser = argparse.ArgumentParser()
    for arg in ("scan", "archive", "cache", "scope", "report"):
        parser.add_argument("--"+arg, required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--archive-commit", required=True)
    parser.add_argument("--events", type=Path)
    parser.add_argument("--official-context", type=Path, default=Path("docs/academy-v3-official-context-2026-12-27.json"))
    parser.add_argument("--official-context-refresh", type=Path)
    parser.add_argument("--stats-cache", type=Path)
    args = parser.parse_args()
    from experiments.model_validation.shadow import valid_source_commit
    if not all(valid_source_commit(v) for v in (args.source_commit, args.archive_commit)):
        raise ValueError("Invalid source revision")
    scan, archive, cache, scope = (json.loads(p.read_text()) for p in (args.scan, args.archive, args.cache, args.scope))
    now = datetime.now(timezone.utc)
    result = build(scan, archive, cache, scope, now)
    from .structural_dossiers_v3 import enrich
    enrich(result, cache, scope, now)
    from . import official_standings_v3
    from . import france_calendar_v3
    from . import context_v3, official_fixtures_v3
    registry=context_v3.merge_registries(context_v3.load(args.official_context),context_v3.load(args.official_context_refresh))
    previous=None
    if args.report.exists():
        try:
            previous=json.loads(args.report.read_text())
        except (OSError,ValueError):
            pass
    official_standings_v3.enrich(result,cache,now,api_key=os.environ.get("PITCHAPI_API_KEY"),previous=previous)
    from . import france_standings_crosscheck
    for spec in france_standings_crosscheck.SPECS:
        france_standings_crosscheck.enrich(result,now,token=os.environ.get("FOOTBALL_DATA_ORG_TOKEN"),previous=previous,spec=spec)
    for spec in france_standings_crosscheck.ALTERNATIVE_SPECS:
        france_standings_crosscheck.enrich(result,now,token=os.environ.get("APIFOOTBALL_API_KEY"),previous=previous,spec=spec)
    for spec in france_standings_crosscheck.SPORTMONKS_SPECS:
        france_standings_crosscheck.enrich(result,now,token=os.environ.get("SPORTMONKS_API_TOKEN"),previous=previous,spec=spec)
    france_calendar_v3.enrich(result,now,scan_matches=scan.get("all_matches"),registry=registry,archive=archive,previous=previous)
    from . import france_reviewed_round
    france_reviewed_round.apply(result,registry,scan.get("all_matches"),now)
    registry=official_fixtures_v3.collect(result,cache,registry,now,scan_matches=scan.get("all_matches"),fetch_club=official_fixtures_v3.fetch_spfl_club)
    from . import reviewed_league_calendar
    from .live_segunda_context import fetch_table as fetch_segunda, fetch_finals as fetch_segunda_finals
    key=os.environ.get("PITCHAPI_API_KEY")
    reviewed_league_calendar.apply(result,registry,scan.get("all_matches"),now,
        archive=archive,fetch_segunda=fetch_segunda,
        fetch_segunda_recent=(lambda when:fetch_segunda_finals(when,key)) if key else None)
    context_v3.enrich(result,cache,registry,now)
    from . import stake_gap_precheck
    stake_gap_precheck.enrich(result,now)
    from . import independent_calendar_v3
    independent_calendar_v3.enrich(result,now,scan_matches=scan.get("all_matches"),previous=previous,
        token=os.environ.get("FOOTBALL_DATA_ORG_TOKEN"),coverage=True)
    if args.events and args.stats_cache:
        from . import complementary_v3 as optional
        event_data = json.loads(args.events.read_text())
        archive_index = {r["id"]:r for r in (archive.values() if isinstance(archive,dict) else archive)
                         if isinstance(r,dict) and "id" in r}
        state = json.loads(args.stats_cache.read_text()) if args.stats_cache.exists() else None
        state = optional.collect(result, archive_index, state, now, os.environ.get("PITCHAPI_API_KEY"))
        optional.enrich(result, archive_index, event_data, state, now)
        args.stats_cache.write_text(json.dumps(state, ensure_ascii=False, indent=2)+"\n")
    result.update(source_commit=args.source_commit, archive_commit=args.archive_commit)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "counts": result["counts"], "excluded": result["excluded"]}))


if __name__ == "__main__":
    main()
