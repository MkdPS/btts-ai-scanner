"""Regression coverage for opt-in sporting review; no real club reclassification."""
from copy import deepcopy
from experiments.academy.protocol import classify

def evidence():
    return dict(source_url="https://www.transfermarkt.com/example", published_date="2025-07-01", reviewer="test", reason="synthetic test evidence")

def rows():
    return [dict(evidence(), team="synthetic", league="test", season=y,
                 completed_season=True, level="TOP1", structural_review_approved=True,
                 relative_market_value_evidence=evidence()) for y in range(2020,2025)]

def evaluate(data, **kwargs):
    return classify(data, "synthetic", "test", 2025, "2025-08-01", **kwargs)

def test_sporting_policy_without_budget_or_ambition():
    assert evaluate(rows(), structural_policy="sporting-review-v1") == "TOP1"
    assert evaluate(rows()) is None

def test_sporting_policy_requires_approval_and_market_evidence():
    for key in ("structural_review_approved", "relative_market_value_evidence"):
        data = rows()
        del data[0][key]
        assert evaluate(data, structural_policy="sporting-review-v1") is None

def test_sporting_policy_rejects_future_or_wrong_provider():
    for change in (dict(published_date="2025-08-02"), dict(source_url="https://example.org/value")):
        data = rows()
        data[0]["relative_market_value_evidence"].update(change)
        assert evaluate(data, structural_policy="sporting-review-v1") is None

def test_legacy_cohort_remains_default():
    data = rows()
    for row in data:
        row.update(budget_evidence=evidence(), ambition_evidence=evidence())
    assert evaluate(data) == evaluate(deepcopy(data), structural_policy="legacy") == "TOP1"


def d2_inputs(previous=2):
    from experiments.academy.promotion import D2_LEAGUES, PROTOCOL
    league = next(iter(D2_LEAGUES))
    data = rows()
    for row in data:
        division = previous if row["season"] == 2024 else 2
        row.update(league=league, protocol=PROTOCOL, source_division=division,
                   division_evidence=evidence(), equivalence_evidence=evidence(),
                   rules_evidence=evidence())
    profile = dict(evidence(), team="synthetic", league=league, season=2025,
                   protocol=PROTOCOL, previous_division=previous,
                   rules_evidence=evidence(), transition_evidence=evidence(),
                   corroborated_level="TOP1", promotion_eligible=True,
                   eligibility_evidence=evidence(), transition_level_evidence=evidence())
    return data, profile, league

def evaluate_d2(data, profile, league, **kwargs):
    from experiments.academy.promotion import classify_d2
    return classify_d2(data, profile, "synthetic", league, 2025, "2025-08-01", **kwargs)

def test_d2_sporting_policy_without_financial_gates():
    data, profile, league = d2_inputs()
    assert evaluate_d2(data, profile, league, structural_policy="sporting-review-v1") == "TOP1"
    assert evaluate_d2(data, profile, league) is None

def test_d2_transition_and_promotion_rules_remain_mandatory():
    for previous in (1, 3):
        data, profile, league = d2_inputs(previous)
        assert evaluate_d2(data, profile, league, structural_policy="sporting-review-v1") == "TOP1"
        for key in ("transition_level_evidence", "rules_evidence", "eligibility_evidence"):
            incomplete = deepcopy(profile)
            del incomplete[key]
            assert evaluate_d2(data, incomplete, league, structural_policy="sporting-review-v1") is None

def test_d2_rejects_unapproved_structural_review():
    data, profile, league = d2_inputs()
    data[0]["structural_review_approved"] = False
    assert evaluate_d2(data, profile, league, structural_policy="sporting-review-v1") is None
