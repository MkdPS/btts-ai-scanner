"""Chronological contextual features. Descriptive only, never a selection score.

An observation is a verified completed domestic league match, from one team's
perspective. Ordered goals are optional and must reconcile with FT (and HT
when available); absent/incoherent event data never become negative evidence.
"""
from dataclasses import dataclass
from datetime import date
from collections import Counter

VERSION = "context-v1"
WINDOWS = (5, 10, 20)


@dataclass(frozen=True)
class Goal:
    side: str  # credited scoring side, not own-goal player's team
    period: int  # 1/2, including corresponding stoppage time
    minute: int
    kind: str = "unknown"  # open_play, penalty, own_goal, other, unknown


@dataclass(frozen=True)
class Observation:
    match_id: str
    day: date
    venue: str
    opponent: str
    opponent_level: int | None
    scored: int
    conceded: int
    ht_scored: int | None = None
    ht_conceded: int | None = None
    goals: tuple[Goal, ...] | None = None
    competition: str = "league"


def count_rate(values):
    known = [v for v in values if type(v) is bool]
    n = len(known)
    yes = sum(known)
    return dict(yes=yes, n=n, rate_pct=round(100*yes/n, 2) if n else None)


def valid_score(m):
    return (m.venue in ("home", "away") and type(m.scored) is int
            and type(m.conceded) is int and min(m.scored, m.conceded) >= 0
            and isinstance(m.day, date) and bool(m.match_id) and bool(m.opponent))


def ht(m, side):
    full, half = ((m.scored, m.ht_scored) if side == "team" else
                  (m.conceded, m.ht_conceded))
    if full == 0:
        return False
    return half > 0 if type(half) is int and 0 <= half <= full else None


def sequence(m):
    """The input order is explicitly sourced. Never sort equal-minute goals."""
    goals = m.goals
    if goals is None or not isinstance(goals, tuple):
        return None
    if any(not isinstance(g, Goal) or g.side not in ("team","opponent")
           or type(g.period) is not int or g.period not in (1,2)
           or type(g.minute) is not int or not 0 <= g.minute <= 150
           or (g.period == 2 and g.minute < 45)
           or g.kind not in ("open_play","penalty","own_goal","other","unknown")
           for g in goals):
        return None
    if any((a.period, a.minute) > (b.period,b.minute) for a,b in zip(goals,goals[1:])):
        return None
    counts = Counter(g.side for g in goals)
    if (counts["team"],counts["opponent"]) != (m.scored,m.conceded):
        return None
    for side, expected in (("team",m.ht_scored),("opponent",m.ht_conceded)):
        if expected is not None and (type(expected) is not int or
            sum(g.side == side and g.period == 1 for g in goals) != expected):
            return None
    return goals


def event_indicators(m):
    g = sequence(m)
    if g is None:
        return {}
    first = g[0].side if g else None
    diff = 0
    was_ahead = was_behind = lost_lead = equalized = regained = False
    for e in g:
        before = diff
        diff += 1 if e.side == "team" else -1
        if before > 0 and diff == 0:
            lost_lead = True
        if before < 0 and diff == 0:
            equalized = True
        if before == 0 and diff > 0 and lost_lead:
            regained = True
        was_ahead |= diff > 0
        was_behind |= diff < 0
    kinds_known = all(e.kind != "unknown" for e in g if e.side == "team")
    return dict(opening=first == "team",
                reaction=any(e.side == "team" for e in g[1:]) if first == "opponent" else None,
                equalized=equalized if was_behind else None,
                lead_lost=lost_lead if was_ahead else None,
                regain=regained if lost_lead else None,
                late_scored=any(e.side == "team" and e.period == 2 and e.minute > 75 for e in g),
                late_conceded=any(e.side == "opponent" and e.period == 2 and e.minute > 75 for e in g),
                scored_excl_penalty_og=any(e.side=="team" and e.kind not in ("penalty","own_goal") for e in g) if kinds_known else None)


def prior_window(history, cutoff, window, venue=None):
    if window not in WINDOWS:
        raise ValueError("unsupported fixed window")
    rows = [m for m in history if m.competition=="league" and valid_score(m) and m.day < cutoff]
    # Do not let duplicate or contradictory observations inflate denominators.
    counts = Counter(m.match_id for m in rows)
    day_counts = Counter(m.day for m in rows)
    rows = [m for m in rows if counts[m.match_id]==1 and day_counts[m.day]==1]
    rows = sorted(rows,key=lambda m:m.day,reverse=True)[:window]
    return [m for m in rows if venue is None or m.venue == venue]


def known_level(level):
    return type(level) is int and 1 <= level <= 4


def profile(history, cutoff, opponent_level, window=10, venue=None):
    """Level 1 strongest; 4 is inferior rank-band in proxy audit, not TOP4.
    Compare opponent historical level as documented at the prior match, not its
    later rank. Venue split is within the fixed window (not a longer lookback).
    """
    rows = prior_window(history, cutoff, window, venue)
    relevant = [m for m in rows if known_level(m.opponent_level)]
    refs = [m for m in relevant if known_level(opponent_level) and m.opponent_level <= opponent_level]
    weak = [m for m in relevant if known_level(opponent_level) and m.opponent_level >= opponent_level]
    ev = [event_indicators(m) for m in rows]
    metrics = dict(
        scored=count_rate(m.scored>0 for m in rows),
        conceded=count_rate(m.conceded>0 for m in rows),
        reference=count_rate(m.scored>0 for m in refs),
        conceded_comparable_or_weaker=count_rate(m.conceded>0 for m in weak),
        first_half_scored=count_rate(ht(m,"team") for m in rows),
        first_half_conceded=count_rate(ht(m,"opponent") for m in rows),
    )
    for k in ("opening","reaction","equalized","lead_lost","regain","late_scored","late_conceded","scored_excl_penalty_og"):
        metrics[k] = count_rate(e.get(k) for e in ev)
    return dict(window=window, venue=venue or "all", matches=len(rows),
                level_known=len(relevant), event_known=sum(bool(e) for e in ev),
                metrics=metrics,
                reference_matches=[dict(day=m.day.isoformat(),opponent=m.opponent,
                                        scored=m.scored,venue=m.venue)
                                   for m in refs if m.scored>0])


def four_directions(a,b):
    """Return evidence in both directions, no independence assumption or odds."""
    return dict(a_attack=a["metrics"]["reference"],
                b_defence=b["metrics"]["conceded_comparable_or_weaker"],
                b_attack=b["metrics"]["reference"],
                a_defence=a["metrics"]["conceded_comparable_or_weaker"])


def satisfies(metric, minimum=3, threshold=70):
    """Experimental fixed filter; None = insufficient data, not a negative."""
    return None if metric["n"] < minimum else metric["rate_pct"] >= threshold


def combined_state(metrics, minimum=3, threshold=70):
    states = [satisfies(m,minimum,threshold) for m in metrics]
    if any(x is None for x in states):
        return "insufficient"
    return "confirmed" if all(states) else "not_confirmed"
