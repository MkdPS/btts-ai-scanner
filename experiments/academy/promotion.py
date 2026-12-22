"""Approved D2 Academy structural model, not an automatic classification.

Season level is a reviewed equivalence to the target D2, NOT a D1 European
category. Every historical cross-tier equivalence requires dated evidence.
Promoted/relegated starting hypotheses are never strict classifications.
"""
from app.team_goal_evidence import DIVISIONS
from .protocol import classify, evidence_ok, LEVELS

PROTOCOL = 'academy-d2-promotion-v1'
D2_LEAGUES = {lid: code for lid, code in DIVISIONS.items() if code.endswith('.2')}


def indicative_level(previous_division):
    if type(previous_division) is not int:
        return None
    if previous_division == 1:
        return ['TOP1', 'TOP2']
    if previous_division == 3:
        return ['TOP4']
    return None


def classify_d2(rows, profile, team, league, year, cutoff, *, structural_policy="legacy"):
    """Four of five completed seasons, cross-tier identity and reason verified.

    Legacy policy preserves historical cohorts. Sporting review is opt-in and
    excludes budget and ambition gates. Historical source division and mapping are individually
    documented; actual division membership alone never supplies a level.
    A current structural profile and the season-specific promotion regulation
    must be available; current poor results do not override structural history.
    """
    if structural_policy not in ("legacy", "sporting-review-v1"):
        raise ValueError("Unknown structural policy")
    required = ("rules_evidence", "transition_evidence")
    if structural_policy == "legacy":
        required += ("budget_evidence", "ambition_evidence")
    if league not in D2_LEAGUES or not isinstance(profile, dict) or not isinstance(rows, list):
        return None
    if (profile.get('team') != team or profile.get('league') != league or profile.get('season') != year
        or profile.get('protocol') != PROTOCOL or not evidence_ok(profile, cutoff)
        or any(not evidence_ok(profile.get(k), cutoff) for k in required)):
        return None
    previous = profile.get('previous_division')
    if type(previous) is not int or previous not in (1,2,3):
        return None
    selected = [r for r in rows if isinstance(r,dict) and r.get('team') == team and r.get('league') == league
                and type(r.get('season')) is int and r['season'] in range(year-5,year)]
    if len(selected) != 5 or {r['season'] for r in selected} != set(range(year-5,year)):
        return None
    for r in selected:
        div = r.get('source_division')
        if (r.get('protocol') != PROTOCOL or type(div) is not int or div < 1
            or not evidence_ok(r.get('division_evidence'), cutoff)
            or not evidence_ok(r.get('equivalence_evidence'), cutoff)):
            return None
        if div == 2 and not evidence_ok(r.get('rules_evidence'), cutoff):
            return None
        # All rows represent the *same target D2* under the evidence mapping.
        if r['season'] == year-1 and div != previous:
            return None
    level = classify(selected, team, league, year, cutoff, structural_policy=structural_policy)
    if level is None:
        return None
    # An immediate transition is explicitly supported, not inferred from rank
    # or automatic relegation/promotion. Evidence of current structural
    # suitability must cover this level, regardless of current league position.
    if profile.get('corroborated_level') != level:
        return None
    if previous != 2 and not evidence_ok(profile.get('transition_level_evidence'), cutoff):
        return None
    # The promotion objective has to be legally/sportingly attainable. Reserve
    # sides may be ineligible under their federation's season-specific rules.
    if level in ('TOP1','TOP2','TOP3') and (profile.get('promotion_eligible') is not True
        or not evidence_ok(profile.get('eligibility_evidence'),cutoff)):
        return None
    return level


def structurally_eligible(target, opponent, side):
    if target not in LEVELS or opponent not in LEVELS or side not in ('home','away'):
        return False
    if target not in LEVELS[:4 if side=='home' else 2]:
        return False
    # TOP4 vs TOP4 is only possible with an independent positive disparity claim.
    return LEVELS.index(target) < LEVELS.index(opponent) or target == opponent == 'TOP4'
