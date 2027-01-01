"""Deduplicate targeted calendar research; not an admission or API request."""
from collections import Counter
from datetime import datetime, timedelta
from .protocol_v3 import ldem_gain_allowed


def _instant(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result if result.tzinfo is not None else None
    except (AttributeError, TypeError, ValueError):
        return None


def _identity(row):
    i = row.get("research_identity") or {}
    fields = (row.get("match_id"), i.get("league_id"), i.get("season"),
              i.get("home_team_id"), i.get("away_team_id"))
    kick = _instant(row.get("kickoff_datetime_utc"))
    return (*fields, kick) if kick and all(isinstance(v, str) and v for v in fields) and fields[3] != fields[4] else None


def build(rows, now):
    """Only direct competitor calendar checks for structurally validated rows.
    Unknown extra criteria stay visible; a complete gap is not a proven stake.
    """
    identities = {}
    for row in rows:
        identity = _identity(row)
        if identity:
            identities.setdefault(identity[0], set()).add(identity)
    counts = Counter()
    groups = {}
    seen = set()
    for row in rows:
        ev = row.get("stake_gap_precheck") or {}
        if ev.get("status") != "potential_gap_calendar_required" or "stake" not in (row.get("missing") or []):
            continue
        identity = _identity(row)
        side, method = row.get("side"), row.get("method")
        candidate = (identity, side, method)
        if candidate in seen:
            continue
        seen.add(candidate)
        counts["potential_gap_dossiers"] += 1
        if not identity or len(identities[identity[0]]) != 1 or side not in ("home", "away") or method not in ("team_goal", "ldem"):
            counts["identity_hold"] += 1
            continue
        mid, league, season, home, away, kick = identity
        if not now < kick <= now + timedelta(days=7):
            counts["outside_window"] += 1
            continue
        if row.get("structural_admission") is not True:
            counts["structure_pending"] += 1
            continue
        auto = row.get("automatic_context") or {}
        if (row.get("fixture_hold") or row.get("negative_top_evidence") or row.get("history_refresh_required")
                or (auto.get("disparity") or {}).get("decision") is False
                or any(v.get("decision") is False for v in (auto.get("qualitative") or {}).values())):
            counts["other_blocker"] += 1
            continue
        target = home if side == "home" else away
        competitors = ev.get("direct_competitor_ids")
        gaps = [b for b in ev.get("reviewed_boundaries", []) if b.get("gap_eligible") is True
                and type(b.get("gap_points")) is int and 0 <= b["gap_points"] <= 3
                and b.get("direction") in ("defend", "gain")
                and (method != "ldem" or ldem_gain_allowed(now.date().isoformat()) or b["direction"] == "defend")]
        if (ev.get("admission_use") is not False or ev.get("stake_verified") is not False
                or (ev.get("league_id"), ev.get("season"), ev.get("target_team_id")) != (league, season, target)
                or not isinstance(competitors, list) or not all(isinstance(v, str) and v and v != target for v in competitors)
                or not gaps):
            counts["identity_hold"] += 1
            continue
        counts["calendar_priority_dossiers"] += 1
        group = groups.setdefault(identity, dict(match_id=mid, league_id=league, season=season,
            home_team_id=home, away_team_id=away, kickoff_datetime_utc=kick.isoformat(),
            direct_competitor_ids=set(), candidates=[], min_gap_points=3))
        group["direct_competitor_ids"].update(competitors)
        min_gap = min(b["gap_points"] for b in gaps)
        group["min_gap_points"] = min(group["min_gap_points"], min_gap)
        group["candidates"].append(dict(method=method, side=side, target_team_id=target,
            min_gap_points=min_gap, other_pending_criteria=sorted(set(row["missing"]) - {"stake"})))
    result = []
    for group in groups.values():
        group["direct_competitor_ids"] = sorted(group["direct_competitor_ids"])
        group["candidates"].sort(key=lambda v: (v["method"], v["side"]))
        result.append(group)
    result.sort(key=lambda v: (v["kickoff_datetime_utc"], v["min_gap_points"], v["match_id"]))
    return dict(admission_use=False, counts=dict(counts), unique_fixtures=len(result), fixtures=result)
