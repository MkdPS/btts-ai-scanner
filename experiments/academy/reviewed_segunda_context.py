"""Build official context only from a fresh independently reviewed full table.

No network calls. Points and all recorded match totals must agree with the
current reconstructed table. Round 20 is held once any fixture is no longer
an independently verified future fixture. Never reuse the pre-round table
during the round, and never infer reserve eligibility or tiebreakers.
"""
import json
from datetime import timedelta
from pathlib import Path
from app.prospective_audit import timestamp
from .context_v3 import verified_fixture

LEAGUE = "l_3kyHLd"
SEASON = "2026/2027"
TABLE = Path(__file__).resolve().parents[2] / "docs/spain-d2-reviewed-standings.json"
TABLE_SOURCE = "https://www.laliga.com/laliga-hypermotion/clasificacion"
RULES_SOURCE = "https://rfef.es/sites/default/files/2026-06/1._CNL_Primera_y_Segunda_Division.pdf"
ROUND_SOURCE = "https://www.laliga.com/laliga-hypermotion/resultados/2026-27/jornada-20"
RULES_BASIS = "rfef_2026_27_direct_promotion_playoff_and_sporting_survival"
RESERVE_SOURCES = {
    "t_2CjdmV": "https://www.realsociedad.eus/es/equipo/sanse",
    "t_4YXkkv": "https://rccelta.es/fundacion/actualidad/el-celta-fortuna-hace-historia-y-asciende-a-segunda-division/",
}
FIELDS = ("points", "played", "wins", "draws", "losses", "goals_for", "goals_against", "goal_difference")


def boundaries():
    return [dict(rank=r, kind=k) for r,k in ((2,"promotion"),(6,"playoff"),(18,"survival"))]


def valid_rules(snapshot, now):
    """Only these exact reviewed rules and the non-redistribution case pass.

    RFEF arts 15–16 exclude reserves from promotion/playoffs and redistribute
    their slots. For now we admit the nominal top-six boundary only when no
    reserve could reach it even with three points and all rivals losing.
    """
    try:
        if (snapshot.get("league_id") != LEAGUE or snapshot.get("season") != SEASON
                or snapshot.get("division") != 2 or snapshot.get("round_id") != "20"
                or snapshot.get("rules_source") != RULES_SOURCE
                or snapshot.get("table_source") != TABLE_SOURCE
                or snapshot.get("calendar_source") != ROUND_SOURCE
                or snapshot.get("rules_basis") != RULES_BASIS
                or snapshot.get("rules_articles") != [15,16]
                or snapshot.get("reserve_sources") != RESERVE_SOURCES
                or snapshot.get("boundaries") != boundaries()
                or now.date().isoformat() < "2027-01-01"):
            return False
        rows = snapshot["standings"]
        points = {r["team_id"]:r["points"] for r in rows}
        if (len(rows)!=22 or len(points)!=22 or not set(RESERVE_SOURCES)<=set(points)
                or any(type(p) is not int or p<0 for p in points.values())):
            return False
        sixth = sorted((p for t,p in points.items() if t not in RESERVE_SOURCES), reverse=True)[5]
        return all(points[t]+3 < sixth for t in RESERVE_SOURCES)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return False


def fresh(stamp, now):
    stamp = timestamp(stamp)
    return bool(stamp and stamp<=now and now-stamp<=timedelta(hours=24))


def build(report, registry, now, table_path=TABLE):
    """Require agreement of all 22 rows and all 11 upcoming fixtures."""
    try:
        if report.get("status") != "fresh":
            return None
        evidence = json.loads(table_path.read_text())
        if (evidence["schema"]!="academy-reviewed-segunda-table-v1"
                or (evidence["league_id"],evidence["season"],evidence["division"])!=(LEAGUE,SEASON,2)
                or evidence["completed_round"]!=19 or evidence["matches"]!=209
                or evidence["table_source"]!=TABLE_SOURCE or not fresh(evidence["as_of"],now)):
            return None
        current = report["current_standings"]
        local = current["leagues"][LEAGUE]
        if (current.get("status")!="reconstructed" or not fresh(current["as_of"],now)
                or (local["season"],local["division"],local["matches"])!=(SEASON,2,209)):
            return None
        rows = evidence["standings"]
        ids = [r["team_id"] for r in rows]
        local_rows = local["standings"]
        by_id = {r["team_id"]:r for r in local_rows}
        if (len(ids)!=22 or len(set(ids))!=22 or len(local_rows)!=22 or set(ids)!=set(by_id)
                or [r["rank"] for r in rows]!=list(range(1,23))
                or [r["points"] for r in rows]!=sorted((r["points"] for r in rows),reverse=True)
                or any(r["played"]!=19 or any(type(r[k]) is not int or r[k]!=by_id[r["team_id"]][k]
                                                for k in FIELDS) for r in rows)):
            return None
        calendar = report["spain_d2_reviewed_calendar"]
        if (calendar["league_id"]!=LEAGUE or calendar["round"]!=20
                or calendar["counts"]!={"fixture_verified":11}
                or not fresh(calendar["observed_at"],now) or len(calendar["fixtures"])!=11):
            return None
        fixtures = []
        for f in calendar["fixtures"]:
            ident = f["research_identity"]
            if (f["status"]!="fixture_verified" or ident["league_id"]!=LEAGUE or ident["season"]!=SEASON):
                return None
            checks = [c for c in registry.get("fixture_checks",[]) if c.get("match_id")==f["match_id"]]
            kick = f["official_kickoff_datetime_utc"]
            row = dict(match_id=f["match_id"], division=2, research_identity=ident, kickoff_datetime_utc=kick)
            if (len(checks)!=1 or not verified_fixture(row,checks[0],now)):
                return None
            fixtures.append(dict(match_id=f["match_id"], home_team_id=ident["home_team_id"],
                                 away_team_id=ident["away_team_id"], kickoff_datetime_utc=kick,
                                 status="not_started",round_id="20",source_url=ROUND_SOURCE))
        if (len({f["match_id"] for f in fixtures})!=11
                or sorted(t for f in fixtures for t in (f["home_team_id"],f["away_team_id"]))!=sorted(ids)):
            return None
        snapshot = dict(league_id=LEAGUE,season=SEASON,division=2,round_id="20",
                        as_of=evidence["as_of"],verified=True,completed_match_reconciled=True,
                        calendar_mode="complete_round",table_source=TABLE_SOURCE,calendar_source=ROUND_SOURCE,
                        rules_source=evidence["rules_source"],rules_basis=RULES_BASIS,
                        rules_articles=evidence["rules_articles"],reserve_sources=evidence["reserve_sources"],
                        standings=rows,fixtures=fixtures,boundaries=boundaries(),
                        archive_as_of=current["as_of"],matched_clubs=22,matched_fixtures=11)
        return snapshot if valid_rules(snapshot,now) else None
    except (OSError, KeyError, TypeError, ValueError, AttributeError, IndexError):
        return None


def apply(report, registry, now):
    proof = report.get("spain_d2_reviewed_calendar")
    if not proof:
        return
    snapshot = build(report, registry, now)
    if snapshot is None:
        report["spain_d2_stake_context"] = dict(status="table_or_calendar_unverified",new_api_calls=0)
        return
    existing = [s for s in registry.get("snapshots",[]) if s.get("league_id")==LEAGUE and s.get("season")==SEASON]
    if existing and existing!=[snapshot]:
        report["spain_d2_stake_context"] = dict(status="existing_snapshot_conflict",new_api_calls=0)
        return
    if not existing:
        registry.setdefault("snapshots",[]).append(snapshot)
    report["spain_d2_stake_context"] = dict(status="verified",matched_clubs=22,matched_fixtures=11,
        as_of=snapshot["as_of"],table_source=TABLE_SOURCE,rules_source=RULES_SOURCE,boundaries=boundaries(),
        reserve_redistribution="not_possible_in_reviewed_round",
        new_api_calls=0,expires_at=min(timestamp(snapshot["as_of"])+timedelta(hours=24),
                                        *(timestamp(f["kickoff_datetime_utc"]) for f in snapshot["fixtures"])).isoformat())
