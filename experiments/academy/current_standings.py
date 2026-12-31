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


# Season-specific, user-confirmed identity; the league's official 20-club
# roster calls the same club both L.R. Vicenza and Vicenza.
VICENZA_LEAGUE = "l_0jy5yE"
VICENZA_SEASON = "2026/2027"
VICENZA_CANONICAL = "t_3ve04n"
VICENZA_ALIAS = "t_0oRsTk"
VICENZA_SOURCE = "https://www.legab.it/news/serie-bkt-2026-2027-curiosita-e-statistiche-delle-20-squadre"
VICENZA_REFERENCE = "https://www.newsnetcalcio24.com/calcio/classifiche/serie-b-2/"


def consolidate_vicenza(lid, season, teams, games, stats, now):
    """Repair only a descriptive table; never rewrite match or history IDs."""
    if (lid, season)!=(VICENZA_LEAGUE,VICENZA_SEASON):
        return stats, None
    ids={VICENZA_CANONICAL,VICENZA_ALIAS}
    present=ids.intersection(teams)
    if len(teams)==20 and len(present)==1:
        return stats, None  # A provider correction needs no second merge.
    if (now.date().isoformat()<"2026-12-31" or len(teams)!=21 or present!=ids
            or teams[VICENZA_CANONICAL].get("team_name")!="LR Vicenza"
            or teams[VICENZA_ALIAS].get("team_name")!="Vicenza"):
        raise ValueError("serie_b_roster_identity_unresolved")
    def canonical(t):
        return VICENZA_CANONICAL if t==VICENZA_ALIAS else t
    pairs=[(g["date"],canonical(g["home_team_id"]),canonical(g["away_team_id"])) for g in games]
    # The two raw IDs must have disjoint appearances. Also refuse duplicate
    # home/away pairings or self-play after mapping, rather than dropping games.
    team_days=Counter((d,t) for d,h,a in pairs for t in (h,a))
    directed=Counter((h,a) for _,h,a in pairs)
    if (any(h==a for _,h,a in pairs) or any(v!=1 for v in team_days.values())
            or any(v!=1 for v in directed.values())):
        raise ValueError("serie_b_alias_fixture_conflict")
    combined=dict(stats[VICENZA_CANONICAL])
    for key in ("played","wins","draws","losses","goals_for","goals_against","points"):
        combined[key]+=stats[VICENZA_ALIAS][key]
    if combined["played"]>38:
        raise ValueError("serie_b_alias_fixture_conflict")
    cleaned={t:dict(v) for t,v in stats.items() if t!=VICENZA_ALIAS}
    cleaned[VICENZA_CANONICAL]=combined
    return cleaned,dict(scope="standings_only",admission_use=False,
        canonical_team_id=VICENZA_CANONICAL,alias_team_id=VICENZA_ALIAS,
        original_names=["LR Vicenza","Vicenza"],original_club_count=21,consolidated_club_count=20,
        original_played=[stats[t]["played"] for t in (VICENZA_CANONICAL,VICENZA_ALIAS)],
        source=VICENZA_SOURCE,reviewed_reference=VICENZA_REFERENCE,reviewed_date="2026-12-31",
        history_and_fixture_ids_unchanged=True)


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
        try:
            stats, identity_repair = consolidate_vicenza(lid,season,teams,games,stats,now)
        except ValueError as exc:
            unavailable[lid] = str(exc)
            continue
        if identity_repair:
            # Merge the sporting totals too. No administrative delta is
            # inferred: both raw entries must have no existing adjustment.
            if any(t in admin for t in (VICENZA_CANONICAL,VICENZA_ALIAS)):
                unavailable[lid] = "serie_b_alias_admin_conflict"
                continue
            stats[VICENZA_CANONICAL]["sporting_points"]=stats[VICENZA_CANONICAL]["points"]
        rows = sorted(stats.values(), key=lambda s:(-s["points"], s["team_id"]))
        for s in rows:
            s["goal_difference"] = s["goals_for"]-s["goals_against"]
            s["rank_min"] = 1+sum(o["points"]>s["points"] for o in rows)
            s["rank_max"] = sum(o["points"]>=s["points"] for o in rows)
        report["leagues"][lid] = {"league_name":lc.get("league_name"), "division":item["division"],
                                  "season":season, "matches":len(games)+len(extra),
                                  "provider_matches":len(games),
                                  "source":report["source"] + (" + reviewed final-score supplement" if extra else "") + (" + reviewed administrative adjustments" if admin else "") + (" + reviewed roster identity consolidation" if identity_repair else ""),
                                  "repair":repair, "identity_repair":identity_repair, "administrative_adjustments":list(admin.values()),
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
    target_id=identity.get(row.get("side", "")+"_team_id")
    other_id=identity.get("away_team_id" if row.get("side") == "home" else "home_team_id")
    repair=league.get("identity_repair")
    if repair:
        # Either raw ID can look up the same descriptive points, but the
        # fixture identity and recent history remain deliberately untouched.
        target_id=repair["canonical_team_id"] if target_id==repair["alias_team_id"] else target_id
        other_id=repair["canonical_team_id"] if other_id==repair["alias_team_id"] else other_id
    target = by_id.get(target_id)
    other = by_id.get(other_id)
    if not target or not other or target is other:
        return None
    points = target["points"]
    return {"source":league.get("source", report["source"]), "repair":league.get("repair"), "administrative_adjustments":league.get("administrative_adjustments", []), "official":False,"as_of":report["as_of"],
            "target":target,"opponent":other,
            "gap_above":min((r["points"]-points for r in rows if r["points"]>points),default=None),
            "gap_below":min((points-r["points"] for r in rows if r["points"]<points),default=None),
            "latest_match_date":league["latest_match_date"]}
