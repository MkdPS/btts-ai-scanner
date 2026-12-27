"""Current-season standings from the existing PitchAPI archive.

Descriptive only: documented administrative adjustments are separate;
official tie-breaks and split-season rules are not inferred. No scraping or promotion to official V3 evidence.
"""
from collections import Counter
from datetime import timedelta

from app.prospective_audit import timestamp
from experiments.model_validation.chronological import clean_archive
from .standings_repair import reconcile
from .standings_adjustments import adjustments


def build(archive, cache, scope, now):
    report = {"source": "PitchAPI /leagues (reconstructed from completed matches)",
              "official": False, "as_of": cache.get("generated_at"), "status": "unavailable",
              "leagues": {}, "unavailable": {}}
    as_of = timestamp(cache.get("generated_at"))
    if not as_of or not as_of <= now or now-as_of > timedelta(hours=24):
        report["reason"] = "stale_or_invalid_archive_timestamp"
        return report
    archived = list(archive.values()) if isinstance(archive, dict) else archive
    if not isinstance(archived, list):
        return report
    cutoff = (as_of.date()-timedelta(days=1)).isoformat()
    groups, _ = clean_archive(archived, cutoff)
    for item in scope["rows"]:
        lid = item.get("provider_id")
        if item.get("status") != "provider_candidate_with_matches" or item.get("division") not in (1, 2) or not lid:
            continue
        lc = cache.get("leagues", {}).get(lid, {})
        season = lc.get("season")
        teams = lc.get("teams", {})
        games = groups.get((lid, season), [])
        unavailable = report["unavailable"]
        if (lc.get("league_id") == lid and season and teams == {}
                and lc.get("teams_count") == 0 and lc.get("matches_processed") == 0
                and not games):
            # A new empty season is not the previous completed season.
            unavailable[lid] = "empty_current_season_snapshot"
            continue
        if (lc.get("league_id") != lid or not season or not isinstance(teams, dict)
                or len(teams) < 6 or lc.get("teams_count") != len(teams)
                or not games or lc.get("matches_processed") != len(games)):
            unavailable[lid] = "archive_cache_mismatch"
            continue
        stats = {t: dict(team_id=t, team_name=v.get("team_name"), played=0, wins=0, draws=0,
                         losses=0, goals_for=0, goals_against=0, points=0) for t,v in teams.items()}
        days = Counter((g["date"], t) for g in games for t in (g["home_team_id"],g["away_team_id"]))
        if set(t for _,t in days) != set(teams) or any(v != 1 for v in days.values()):
            unavailable[lid] = "ambiguous_team_or_date"
            continue
        def add(m):
            h,a,g,b = (m[k] for k in ("home_team_id","away_team_id","score_home","score_away"))
            for team, gf, ga in ((h,g,b),(a,b,g)):
                s=stats[team]; s["played"]+=1; s["goals_for"]+=gf; s["goals_against"]+=ga
                s["wins"]+=int(gf>ga); s["draws"]+=int(gf==ga); s["losses"]+=int(gf<ga)
                s["points"]+=3 if gf>ga else 1 if gf==ga else 0
        for m in games:
            add(m)
        if any(s["played"] != teams[t].get("matches") or not s["team_name"] for t,s in stats.items()):
            unavailable[lid] = "team_history_mismatch"
            continue
        try:
            extra, repair = reconcile(lid, season, teams, games, now, cutoff)
        except ValueError as exc:
            unavailable[lid] = str(exc)
            continue
        for m in extra:
            add(m)
        try:
            admin = adjustments(lid, season, teams, as_of, now)
        except ValueError as exc:
            unavailable[lid] = str(exc)
            continue
        for t, s in stats.items():
            s["sporting_points"] = s["points"]
            s["administrative_delta"] = admin.get(t, {}).get("points_delta", 0)
            s["points"] += s["administrative_delta"]
        rows = sorted(stats.values(), key=lambda s:(-s["points"], s["team_id"]))
        for s in rows:
            s["goal_difference"] = s["goals_for"]-s["goals_against"]
            s["rank_min"] = 1+sum(o["points"]>s["points"] for o in rows)
            s["rank_max"] = sum(o["points"]>=s["points"] for o in rows)
        report["leagues"][lid] = {"league_name":lc.get("league_name"), "division":item["division"],
                                  "season":season, "matches":len(games)+len(extra),
                                  "provider_matches":len(games),
                                  "source":report["source"] + (" + reviewed final-score supplement" if extra else "") + (" + reviewed administrative adjustments" if admin else ""),
                                  "repair":repair, "administrative_adjustments":list(admin.values()),
                                  "latest_match_date":max(m["date"] for m in games+extra), "standings":rows}
    report["status"] = "reconstructed" if report["leagues"] else "unavailable"
    return report


def fixture_context(report, row):
    """Current points and nearest rivals, for human review only."""
    identity = row.get("research_identity", {})
    league = report.get("leagues", {}).get(identity.get("league_id"), {})
    if report.get("status") != "reconstructed" or league.get("season") != identity.get("season"):
        return None
    rows = league["standings"]
    by_id = {r["team_id"]: r for r in rows}
    target = by_id.get(identity.get(row.get("side", "")+"_team_id"))
    other = by_id.get(identity.get("away_team_id" if row.get("side") == "home" else "home_team_id"))
    if not target or not other or target is other:
        return None
    points = target["points"]
    return {"source":league.get("source", report["source"]), "repair":league.get("repair"), "administrative_adjustments":league.get("administrative_adjustments", []), "official":False,"as_of":report["as_of"],
            "target":target,"opponent":other,
            "gap_above":min((r["points"]-points for r in rows if r["points"]>points),default=None),
            "gap_below":min((points-r["points"] for r in rows if r["points"]<points),default=None),
            "latest_match_date":league["latest_match_date"]}
