import json
from pathlib import Path

REGISTER = Path(__file__).resolve().parents[1] / "docs" / "structural-consolidated-register-2026-12-22.json"


def load_register():
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def test_review_register_is_not_production_authority():
    data = load_register()
    assert data["production_activation"] is False
    assert set(data["methods"]) == {"team_goal", "ldem"}
    assert data["rules"]["preserve_frozen_cohorts"] is True
    for club in data["clubs"]:
        assert club["certified"] is False
        assert club["eligible_for_activation"] is False


def test_review_register_has_unique_clubs_and_valid_categories():
    clubs = load_register()["clubs"]
    keys = [(c["country"], c["division"], c["club"]) for c in clubs]
    assert len(keys) == len(set(keys))
    assert all(c["top"] in (1, 2, 3, 4) for c in clubs)
    assert all(c["division"] in (1, 2) for c in clubs)


def test_review_register_preserves_approved_decisions():
    approved = {c["club"]: c["top"] for c in load_register()["clubs"]
                if c["status"] == "user_approved"}
    expected = {"Young Boys": 1, "Basel": 2, "Anderlecht": 3, "Juventus": 2,
                "Manchester United": 2, "Sparta Prague": 2}
    for club, category in expected.items():
        assert approved[club] == category
