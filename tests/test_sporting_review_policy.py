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
