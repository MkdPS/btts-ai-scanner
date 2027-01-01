"""Approved separate Academy methods. V3 never changes the frozen V2 cohorts.

Inputs are verified, completed league matches only. None is unknown, never a pass.
Complementary evidence is descriptive, not an admission gate or a probability.
"""
from math import isfinite

from .protocol import LEVELS, claim, prior_matches, status

VERSION = "academy-v3"
LDEM_GAIN_APPROVAL_DATE = "2027-01-01"


def ldem_gain_allowed(day):
    """Preserve the defend-only policy for pre-approval observations."""
    return day >= LDEM_GAIN_APPROVAL_DATE
METRICS = ("possession", "shots", "shots_on_target", "corners", "xg")
TOP_CONTEXT = ("relative_strength", "stake", "appropriate_opponent", "opponent_defensive_weakness")
LDEM_CONTEXT = ("relative_strength", "stake", "outsider_offensive_behaviour")


def recurrence(values, window=5, minimum=4):
    values = list(values)[-window:]
    if len(values) != window or any(type(v) is not bool for v in values):
        return None
    return sum(values) >= minimum


def conceded(match, team):
    return match.goals(match.away if team == match.home else match.home)


def top_facts(fixture, target, target_history, opponent_history):
    if target not in (fixture.home, fixture.away):
        raise ValueError("Target not in fixture")
    opponent = fixture.away if target == fixture.home else fixture.home
    t = prior_matches(target_history, target, fixture.day) or []
    o = prior_matches(opponent_history, opponent, fixture.day) or []
    venue = fixture.side(target)
    opposing_venue = fixture.side(opponent)
    last = t[-1] if t else None
    relevant = [m for m in o if m.side(opponent) == opposing_venue]
    return {
        "previous_setback": None if last is None else last.points(target) < 3,
        "previous_venue_eligible": None if last is None else venue == "away" or last.side(target) == "away",
        "target_scored_four_of_five": recurrence(m.goals(target) > 0 for m in t),
        "opponent_conceded_four_of_five_at_venue": recurrence(conceded(m, opponent) > 0 for m in relevant),
    }


def ldem_facts(fixture, home_history, away_history):
    h = prior_matches(home_history, fixture.home, fixture.day) or []
    a = prior_matches(away_history, fixture.away, fixture.day) or []
    home, away = fixture.home, fixture.away
    last5 = h[-5:]
    hh = [m for m in h if m.side(home) == "home"]
    aa = [m for m in a if m.side(away) == "away"]
    return {
        "favorite_previous_setback": None if not a else a[-1].points(away) < 3,
        "favorite_conceded_two_away": recurrence((conceded(m, away) > 0 for m in aa), 2, 2),
        "favorite_scored_four_of_five": recurrence(m.goals(away) > 0 for m in a),
        "outsider_wins_gt_losses": None if len(last5) < 5 else sum(m.points(home) == 3 for m in last5) > sum(m.points(home) == 0 for m in last5),
        "outsider_seven_goals": None if len(last5) < 5 else sum(m.goals(home) for m in last5) >= 7,
        "outsider_scored_four_of_five": recurrence(m.goals(home) > 0 for m in h),
        "outsider_scored_two_home": recurrence((m.goals(home) > 0 for m in hh), 2, 2),
    }


def stake(reviews, fixture, league, target, *, defend_only):
    value = claim(reviews, fixture, league, target, "stake")
    if value is not True:
        return value
    row = next(r for r in reviews if isinstance(r, dict) and
               (r.get("league"), r.get("day"), r.get("home"), r.get("away"), r.get("team"), r.get("criterion")) ==
               (league, fixture.day, fixture.home, fixture.away, target, "stake"))
    # Concrete consequence is checked by claim(); urgency must be explicit.
    if type(row.get("urgent")) is not bool:
        return None
    return row["urgent"] and (not defend_only or row["direction"] == "defend")


def evaluate(fixture, league, method, target, home_history, away_history, levels, reviews):
    """Levels must come from a separately approved structural review, never rank alone."""
    if target not in (fixture.home, fixture.away):
        raise ValueError("Target not in fixture")
    opponent = fixture.away if target == fixture.home else fixture.home
    if method == "team_goal":
        histories = (home_history, away_history) if target == fixture.home else (away_history, home_history)
        flags = top_facts(fixture, target, *histories)
        eligible = LEVELS[:4 if target == fixture.home else 2]
        criteria = TOP_CONTEXT
    elif method == "ldem" and target == fixture.away:
        flags = ldem_facts(fixture, home_history, away_history)
        eligible = LEVELS[:2]
        criteria = LDEM_CONTEXT
    else:
        raise ValueError("Unknown method or LDEM favorite not away")
    level, other = levels.get(target), levels.get(opponent)
    flags["eligible_top_venue"] = None if level not in LEVELS else level in eligible
    flags["opponent_structural_level_known"] = True if other in LEVELS else None
    for criterion in criteria:
        if criterion == "stake":
            flags[criterion] = stake(reviews, fixture, league, target, defend_only=method == "ldem" and not ldem_gain_allowed(fixture.day))
        else:
            team = opponent if criterion.startswith("outsider_") else target
            flags[criterion] = claim(reviews, fixture, league, team, criterion)
    return {"protocol": VERSION, "method": method, "flags": flags, "status": status(flags)}


def complementary(last_five, metric_pairs):
    """last_five: five chronological match IDs from verified league history.
    metric_pairs: match ID -> metric -> [team, opponent], same units.
    Missing/invalid values remain unknown; ties do not count as superior.
    """
    result = {}
    valid_window = len(last_five) == 5 and len(set(last_five)) == 5
    for metric in METRICS:
        pairs = [metric_pairs.get(i, {}).get(metric) for i in last_five] if valid_window else []
        flags = []
        for pair in pairs:
            if (isinstance(pair, (tuple, list)) and len(pair) == 2 and
                all(type(x) in (float, int) and isfinite(x) and x >= 0 for x in pair)):
                flags.append(pair[0] > pair[1])
            else:
                flags.append(None)
        result[metric] = {"superior_matches": sum(v is True for v in flags),
                          "known_matches": sum(v is not None for v in flags),
                          "four_of_five": recurrence(flags)}
    return result


def outcome(method, side, score):
    if method not in ("ldem", "team_goal") or side not in ("home", "away") or (method == "ldem" and side != "away"):
        raise ValueError("Invalid method or side")
    if score is None:
        return None
    if len(score) != 2 or any(type(g) is not int or g < 0 for g in score):
        raise ValueError("Invalid final score")
    return all(g > 0 for g in score) if method == "ldem" else score[0 if side == "home" else 1] > 0
