"""User-approved 1 Jan 2027 mixed D1/D2 disparity, not a match admission.

Keep actual division membership separate from rank comparison. Current values
must be from the same complete, explicitly dated observation of the D2 roster.
The user supplied the initial market screenshot; its observation date is not a
fabricated Transfermarkt valuation date. Renew at the agreed Feb/Sep cycle.
"""
from datetime import date
from math import isfinite
from pathlib import Path
import json

POLICY = "user_approved_d2_relegation_disparity_2027-01-01"
APPROVED = date(2027, 1, 1)
ARCHIVE = Path(__file__).resolve().parents[2] / "docs/d2-current-market-2027-01-01.json"
# Explicit source/competition bindings only. A complete current-season roster
# is required, never a generic country match or a historical valuation.
MARKET_SPECS = {
    "l_4DWyTT": ("EN", "GB2", 24,
        "https://www.transfermarkt.fr/championship/startseite/wettbewerb/GB2",
        "user_supplied_screenshot"),
    "l_3kyHLd": ("ES", "ES2", 22,
        "https://www.transfermarkt.fr/laliga2/startseite/wettbewerb/ES2/saison_id/2026",
        "direct_browser_visible_current_season_table"),
}


def load(path=ARCHIVE):
    try:
        data = json.loads(path.read_text())
        return data["snapshots"] if data["schema"] == "academy-d2-current-market-v1" and data["policy"] == POLICY else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _snapshot_valid(s, league, season, checked, fixture_day):
    """Validate the exact competition, full roster and observation window."""
    try:
        country,code,size,source,basis = MARKET_SPECS[league]
        start = date.fromisoformat(s["observed_date"])
        end = date.fromisoformat(s["valid_until_exclusive"])
        next_refresh = date(start.year, 2, 1) if start.month == 1 else (
            date(start.year, 9, 1) if start.month < 9 else date(start.year+1, 2, 1))
        rows = s["rows"]
        return ((s["league_id"], s["season"], s["country"], s["division"], s["market_competition"]) ==
                    (league, season, country, 2, code)
                and s["source_url"] == source
                and s["source_basis"] == basis and s["valuation_date"] is None
                and (s["currency"], s["unit"]) == ("EUR", "million")
                and APPROVED <= start <= checked <= fixture_day < end == next_refresh
                and len(rows) == size and len({r["team_id"] for r in rows}) == size
                and len({r["team_name"] for r in rows}) == size
                and [r["rank"] for r in rows] == list(range(1,size+1))
                and all(type(r["eur_m"]) in (int,float) and isfinite(r["eur_m"]) and r["eur_m"] > 0 for r in rows)
                and [r["eur_m"] for r in rows] == sorted((r["eur_m"] for r in rows), reverse=True)
                and (basis != "direct_browser_visible_current_season_table" or (
                    type(s["total_eur_m"]) in (int,float) and isfinite(s["total_eur_m"])
                    and abs(sum(r["eur_m"] for r in rows)-s["total_eur_m"])<0.000001
                    and len({r["source_club_name"] for r in rows})==size
                    and all(isinstance(r["source_club_name"],str) and r["source_club_name"].strip() for r in rows))))
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def market_pair(row, cache, now, snapshots):
    """Freeze only the two exact values after reconciling every roster ID."""
    try:
        from app.prospective_audit import timestamp
        ident = row["research_identity"]
        league, season = ident["league_id"], ident["season"]
        kick = timestamp(row["kickoff_datetime_utc"])
        if row["division"] != 2 or not kick or not now < kick:
            return None
        found = [s for s in snapshots if _snapshot_valid(s, league, season, now.date(), kick.date())]
        if len(found) != 1:
            return None
        s = found[0]; lc = cache["leagues"][league]
        roster = {i: t["team_name"] for i,t in lc["teams"].items()}
        if lc["season"] != season or lc["league_id"] != league or roster != {r["team_id"]:r["team_name"] for r in s["rows"]}:
            return None
        pair={r["team_id"]:r for r in s["rows"] if r["team_id"] in (ident["home_team_id"],ident["away_team_id"])}
        if len(pair)!=2 or any(pair[ident[role+"_team_id"]]["team_name"]!=row[role+"_team"] for role in ("home","away")):
            return None
        return {k:v for k,v in s.items() if k!="rows"} | dict(policy=POLICY, checked_on=now.date().isoformat(),
            roster_count=len(roster), clubs=pair)
    except (KeyError, TypeError, AttributeError, ValueError):
        return None


def evidence(row):
    """Recalculate the alternate proof without changing the opponent category.

    Four seasons of verified D1 membership vs a lower tier, including actual
    relegation from D1 last season, plus a strictly larger current squad value.
    No comparison of rank numbers from different divisions is made.
    """
    try:
        from .structural_dossiers_v3 import expert_bound, names, source_ok
        from app.prospective_audit import timestamp
        side=row["side"]; other="away" if side=="home" else "home"
        ident=row["research_identity"]; league,season=ident["league_id"],ident["season"]
        a,b=row["structural_dossiers"][side],row["structural_dossiers"][other]
        t,o=ident[side+"_team_id"],ident[other+"_team_id"]
        level=a["user_approved_level"]; e=a["user_expert_validation"]
        kick=timestamp(row["kickoff_datetime_utc"]); market=row["d2_current_market"]
        checked=date.fromisoformat(market["checked_on"])
        y=int(season.split("/")[0]); years=list(range(y-5,y))
        if (row["division"]!=2 or side not in ("home","away") or row["method"] not in ("team_goal","ldem")
                or (row["method"]=="ldem" and side!="away") or t==o or not kick
                or level not in (("TOP1","TOP2") if side=="away" else ("TOP1","TOP2","TOP3"))
                or e["expert_classification"]!=level or date.fromisoformat(e["decision_date"])>checked
                or not expert_bound(a,league,t,season) or checked<APPROVED
                or market["policy"]!=POLICY or league not in MARKET_SPECS
                or market["roster_count"]!=MARKET_SPECS[league][2]):
            return None
        snapshots=[s for s in load() if _snapshot_valid(s,league,season,checked,kick.date())]
        if len(snapshots)!=1:return None
        s=snapshots[0]
        pair=market["clubs"]
        if (set(pair)!={t,o} or any(market.get(k)!=v for k,v in s.items() if k!="rows")
                or pair!={r["team_id"]:r for r in s["rows"] if r["team_id"] in (t,o)}
                or pair[t]["eur_m"]<=pair[o]["eur_m"]):return None
        from .d2_division_history import final_table_path
        paths=[]
        for d,tid in ((a,t),(b,o)):
            p=final_table_path(d["country"],d["club"],years,checked.isoformat(),d["historical_division_path"])
            if ((d["league_id"],d["team_id"],d["season"],d["division"],d["country"])!=(league,tid,season,2,s["country"])
                    or d["club"]!=pair[tid]["team_name"] or d["expected_seasons"]!=years
                    or [r["season_start"] for r in p]!=years or any(
                        type(r["division"]) is not int or r["division"] not in (1,2,3,4,5)
                        or r["club"] not in names(d["country"],2,d["club"])
                        or r["evidence"]["source_type"] not in ("official_final_table","secondary_final_table")
                        or not source_ok(r["evidence"]["source_url"]) for r in p)):
                return None
            paths.append(p)
        comparisons=[dict(season=y,target_division=x["division"],opponent_division=z["division"],
                          superior_division=x["division"]==1 and z["division"]>1)
                     for y,x,z in zip(years,*paths)]
        if paths[0][-1]["division"]!=1 or sum(c["superior_division"] for c in comparisons)<4:
            return None
        return dict(policy=POLICY,target_level=level,comparisons=comparisons,
                    target_eur_m=pair[t]["eur_m"],opponent_eur_m=pair[o]["eur_m"],
                    market_source=s["source_url"],market_source_basis=s["source_basis"],
                    market_observed_date=s["observed_date"],valid_until_exclusive=s["valid_until_exclusive"])
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return None
