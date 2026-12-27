"""Academy methods V2: deterministic evidence gates, no production picks.

No inferred motivation, no probability, no automatic qualification from rank.
Inputs must be verified complete league histories, strictly before fixture day.
The supplied contextual evidence is independently reviewed; this module checks
format, identity and chronology, not the truth of a source.
"""
from collections import Counter
from datetime import date
from urllib.parse import urlparse

VERSION = "academy-v2"
LDEM_FACTS = ("favorite_home_setback", "favorite_conceded_two_away",
              "outsider_wins_gt_losses", "outsider_seven_goals",
              "outsider_scored_two_home")
STATUSES = ("passed", "failed", "unknown")
LEVELS = ("TOP1", "TOP2", "TOP3", "TOP4", "OTHER")


def status(flags):
    if any(v is False for v in flags.values()):
        return "failed"
    if all(v is True for v in flags.values()):
        return "passed"
    return "unknown"


def evidence_ok(row, cutoff):
    if not isinstance(row, dict):
        return False
    try:
        p = urlparse(row["source_url"])
        return (p.scheme == "https" and bool(p.hostname) and not p.username
                and not p.password and date.fromisoformat(row["published_date"]) < date.fromisoformat(cutoff)
                and isinstance(row["reviewer"], str) and bool(row["reviewer"].strip())
                and isinstance(row["reason"], str) and bool(row["reason"].strip()))
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def classify(rows, team, league, year, cutoff, *, structural_policy="legacy"):
    """Five independently sourced completed seasons for the exact team.
    Cumulative strength convention: stronger seasons count for TOP2/3.
    TOP4 requires positive maintenance evidence, not merely non-European rank.
    OTHER is an explicitly documented weaker/non-target club, not imputing TOP4.
    Legacy policy preserves historical cohorts. The opt-in sporting review policy
    requires approved structural review and sourced relative Transfermarkt value
    evidence (dated publication/review before the fixture, exact valuation date
    not required); budget and ambition are not gates. It is not enabled by default.
    """
    if structural_policy not in ("legacy", "sporting-review-v1"):
        raise ValueError("Unknown structural policy")
    if not isinstance(rows, (list, tuple)):
        return None
    selected = [r for r in rows if isinstance(r, dict) and r.get("team") == team
                and r.get("league") == league and r.get("season") in range(year-5, year)]
    if len(selected) != 5 or {r["season"] for r in selected} != set(range(year-5, year)):
        return None
    bands = []
    for r in selected:
        band = r.get("level")
        if (band not in LEVELS or not evidence_ok(r, cutoff)
            or date.fromisoformat(r["published_date"]) < date(r["season"]+1, 1, 1)
            or r.get("completed_season") is not True
            or (structural_policy == "legacy" and (
                not evidence_ok(r.get("budget_evidence"), cutoff)
                or not evidence_ok(r.get("ambition_evidence"), cutoff)))
            or (structural_policy == "sporting-review-v1" and (
                not evidence_ok(r.get("relative_market_value_evidence"), cutoff)
                or urlparse(r["relative_market_value_evidence"]["source_url"]).hostname not in (
                    "transfermarkt.com", "www.transfermarkt.com", "transfermarkt.fr", "www.transfermarkt.fr",
                    "transfermarkt.de", "www.transfermarkt.de",
                    "transfermarkt.be", "www.transfermarkt.be")
                or r.get("structural_review_approved") is not True))):
            return None
        if band == "TOP4" and r.get("maintenance_attested") is not True:
            return None
        bands.append(band)
    for i in range(1,4):
        if sum(b in LEVELS[:i] for b in bands) >= 4:
            return LEVELS[i-1]
    if bands.count("TOP4") >= 4:
        return "TOP4"
    if bands.count("OTHER") >= 4:
        return "OTHER"
    return None


def claim(reviews, fixture, league, team, key):
    """Only exactly matched reviewed positive or negative evidence; otherwise unknown."""
    rows = [r for r in reviews if isinstance(r,dict)
            and (r.get("league"),r.get("day"),r.get("home"),r.get("away"),r.get("team"),r.get("criterion"))
            ==(league,fixture.day,fixture.home,fixture.away,team,key)]
    if len(rows) != 1:
        return None
    r = rows[0]
    if not evidence_ok(r,fixture.day) or r.get("outcome_blinded") is not True or type(r.get("decision")) is not bool:
        return None
    if key == "stake" and (r.get("direction") not in ("gain","defend")
      or r.get("kind") not in ("title","champions_league","europa","conference","survival","promotion")
      or r.get("concrete_consequence") is not True):
        return None
    return r["decision"]


def prior_matches(history, team, day):
    """History for a specific club; reject ambiguous dates or duplicate fixtures.
    A future/same-day row indicates invalid input, not an ignorable result.
    """
    if history is None:
        return None
    rows = list(history)
    if any(m.day >= day or team not in (m.home,m.away) or len(m.ft)!=2
        or any(type(x) is not int or x < 0 for x in m.ft) for m in rows):
        raise ValueError("Invalid non-prior or non-team result")
    if len({m.day for m in rows}) != len(rows):
        raise ValueError("Ambiguous team match date")
    return sorted(rows, key=lambda m:m.day)


def top_facts(fixture, team, history, level):
    if team not in (fixture.home,fixture.away):
        raise ValueError("Target not in fixture")
    rows = prior_matches(history,team,fixture.day)
    venue = fixture.side(team)
    available = None if level is None else level in LEVELS[:4 if venue=="home" else 2]
    previous = rows[-1] if rows else None
    return {
        "eligible_top_venue": available,
        "previous_opposite_venue": None if previous is None else previous.side(team)!=venue,
        "previous_setback": None if previous is None else previous.points(team)<3,
    }


def ldem_facts(fixture, home_history, away_history):
    h = prior_matches(home_history,fixture.home,fixture.day)
    a = prior_matches(away_history,fixture.away,fixture.day)
    away_last = a[-1] if a else None
    aa = [m for m in a or [] if m.side(fixture.away)=="away"][-2:]
    hh = [m for m in h or [] if m.side(fixture.home)=="home"][-2:]
    last5 = (h or [])[-5:]
    wins = sum(m.points(fixture.home)==3 for m in last5)
    losses = sum(m.points(fixture.home)==0 for m in last5)
    goals = sum(m.goals(fixture.home) for m in last5)
    flags = {
        "favorite_home_setback": None if away_last is None else (
            away_last.side(fixture.away)=="home" and away_last.points(fixture.away)<3),
        "favorite_conceded_two_away": None if len(aa)<2 else all(m.goals(m.home)>0 for m in aa),
        "outsider_wins_gt_losses": None if len(last5)<5 else wins>losses,
        "outsider_seven_goals": None if len(last5)<5 else goals>=7,
        "outsider_scored_two_home": None if len(hh)<2 else all(m.goals(fixture.home)>0 for m in hh),
    }
    # Concentration is shown, never turned into an invented cutoff.
    return flags, {
        "previous_favorite": None if away_last is None else {
            "day":away_last.day,"venue":away_last.side(fixture.away),"points":away_last.points(fixture.away)},
        "away_conceded": [m.goals(m.home) for m in aa],
        "home_goals_last_five": [m.goals(fixture.home) for m in last5],
        "home_wins_last_five": wins,"home_losses_last_five":losses,
        "home_scored_last_two_home":[m.goals(fixture.home) for m in hh],
        "home_matches_scored_last_five":sum(m.goals(fixture.home)>0 for m in last5),
    }


def top_evaluation(fixture, league, team, history, levels, reviews):
    flags=top_facts(fixture,team,history,levels.get(team))
    # Separate qualitative disparity: TOP4 vs OTHER or same-category pair
    # requires positive source evidence; no blanket comparison from rank.
    for criterion in ("relative_strength","stake","appropriate_opponent","opponent_defensive_weakness"):
        flags[criterion]=claim(reviews,fixture,league,team,criterion)
    return {"flags":flags,"status":status(flags)}


def ldem_evaluation(fixture, league, home_history,away_history,levels,reviews):
    flags, details = ldem_facts(fixture,home_history,away_history)
    level=levels.get(fixture.away)
    flags["favorite_top_1_2"]=None if level is None else level in ("TOP1","TOP2")
    for criterion in ("relative_strength","stake","favorite_scoring_capacity"):
        flags[criterion]=claim(reviews,fixture,league,fixture.away,criterion)
    for criterion in ("outsider_offensive_behaviour","outsider_goal_distribution"):
        flags[criterion]=claim(reviews,fixture,league,fixture.home,criterion)
    # Outsider defense & reaction after conceding are science extensions only.
    optional={k:claim(reviews,fixture,league,fixture.home,k) for k in
              ("outsider_defensive_weakness","outsider_reaction","outsider_comparable_opposition")}
    return {"flags":flags,"status":status(flags),"details":details,"optional":optional}
