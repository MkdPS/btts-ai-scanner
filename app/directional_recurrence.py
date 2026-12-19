"""Descriptive pre-match directional goal-period watchlist; NOT a calibrated prediction.

Only complete, time-ordered windows within one domestic league/season.
Both the team scoring and the opposing team conceding must reach 75%
within the same market. Venue rates are independent supporting diagnostics.
"""
from datetime import date, datetime, timedelta, timezone

from .recurrence_engine import _is_league_competition

THRESHOLD = 75
WINDOWS = (10, 20)
MARKETS = ("first_half", "late_goal")
VENUE_MINIMUM = 5
RULES = ("team_recurrence", "opponent_concordance", "venue_concordance")


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except ValueError:
        return None


def window_profile(rows, window, cutoff, venue, market):
    """Complete last N league matches before UTC date, never skip missing events."""
    if window not in WINDOWS or venue not in ("home", "away") or market not in MARKETS:
        raise ValueError("Invalid recurrence window or venue")
    if not isinstance(rows, list):
        return None
    ordered = []
    for row in rows:
        try:
            day = date.fromisoformat(row["date"][:10])
        except (KeyError, TypeError, ValueError):
            return None
        if day < cutoff:
            ordered.append((day, row))
    ordered.sort(key=lambda x: x[0], reverse=True)
    if len(ordered) < window:
        return None
    # A same-day duplicate is ambiguous, including one at the boundary.
    if len({day for day, _ in ordered}) != len(ordered):
        return None
    selected = [r for _, r in ordered[:window]]
    for r in selected:
        if (r.get("event_available") is not True or r.get("venue") not in ("home", "away")
                or type(r.get(f"{market}_scored")) is not bool
                or type(r.get(f"{market}_conceded")) is not bool):
            return None
    at_venue = [r for r in selected if r["venue"] == venue]
    def counts(sample):
        return {"matches": len(sample), "scored": sum(r[f"{market}_scored"] for r in sample),
                "conceded": sum(r[f"{market}_conceded"] for r in sample)}
    return {"all": counts(selected), "venue": counts(at_venue)}


def rate(counts, field, minimum=1):
    return 100 * counts[field] / counts["matches"] if counts["matches"] >= minimum else None


def directional_profile(team, opponent):
    """Never use opponent's scoring frequency to label the selected team's goal."""
    attack = rate(team["all"], "scored")
    defence = rate(opponent["all"], "conceded")
    attack_venue = rate(team["venue"], "scored", VENUE_MINIMUM)
    defence_venue = rate(opponent["venue"], "conceded", VENUE_MINIMUM)
    return {
        "team_scored_rate": attack, "opponent_conceded_rate": defence,
        "team_venue_scored_rate": attack_venue, "opponent_venue_conceded_rate": defence_venue,
        "team": team, "opponent": opponent,
        "rules": {
            "team_recurrence": attack >= THRESHOLD,
            "opponent_concordance": min(attack, defence) >= THRESHOLD,
            "venue_concordance": (attack_venue is not None and defence_venue is not None
                                  and min(attack, defence, attack_venue, defence_venue) >= THRESHOLD),
        },
    }


def build_directional_watchlist(matches, cache, window, now, market):
    """Reuse the upcoming fixture scan and cache; no live feed or extra calls."""
    if window not in WINDOWS or market not in MARKETS:
        raise ValueError("Invalid recurrence market or window")
    generated = timestamp(cache.get("generated_at"))
    response = {"status": "ok", "market": market, "window": window, "threshold": THRESHOLD,
                "prediction_type": "pre_match_directional_concordance", "fixtures_checked": len(matches),
                "eligible_fixtures": 0, "matches_count": 0, "candidates": [],
                "notice": "Surveillance avant match : les deux récurrences doivent atteindre 75 %. Fréquence historique, pas probabilité calibrée ni sélection officielle."}
    if not generated or not timedelta(0) <= now - generated <= timedelta(hours=72):
        response["status"] = "stale_history"
        return response
    seen = set()
    for match in matches:
        kickoff = timestamp(match.get("time_utc"))
        status = str(match.get("status", "")).lower().replace("-", "_").replace(" ", "_")
        mid = str(match.get("id") or "")
        if not mid or mid in seen or kickoff is None or kickoff <= now or status not in {"not_started", "scheduled", "upcoming", "fixture"}:
            continue
        seen.add(mid)
        league = match.get("league") or {}
        home, away = match.get("home_team") or {}, match.get("away_team") or {}
        if not all(isinstance(v, dict) for v in (league, home, away)):
            continue
        history = (cache.get("leagues") or {}).get(str(league.get("id"))) or {}
        if not _is_league_competition(history):
            continue
        # Reject explicit season mismatches; cache is league-season scoped.
        if match.get("season") is not None and str(match["season"]) != str(history.get("season")):
            continue
        teams = history.get("teams") or {}
        hid, aid = str(home.get("id") or ""), str(away.get("id") or "")
        if not hid or not aid or hid == aid:
            continue
        cutoff = min(now.date(), kickoff.date())
        hp = window_profile((teams.get(hid) or {}).get("recent_matches"), window, cutoff, "home", market)
        ap = window_profile((teams.get(aid) or {}).get("recent_matches"), window, cutoff, "away", market)
        if hp is None or ap is None:
            continue
        response["eligible_fixtures"] += 1
        for side, team, opponent, tp, op in (("home", home, away, hp, ap), ("away", away, home, ap, hp)):
            profile = directional_profile(tp, op)
            if profile["rules"]["opponent_concordance"]:
                response["candidates"].append({"match_id": mid, "kickoff_datetime_utc": kickoff.isoformat(),
                    "league": league.get("name"), "home_team": home.get("name"), "away_team": away.get("name"),
                    "team_id": str(team["id"]), "team_name": team.get("name"), "side": side,
                    **profile})
    response["matches_count"] = len({r["match_id"] for r in response["candidates"]})
    response["candidates"].sort(key=lambda r: (r["kickoff_datetime_utc"], r["match_id"], r["side"]))
    return response
