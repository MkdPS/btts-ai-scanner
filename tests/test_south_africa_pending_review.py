"""Pending South Africa dossiers are documentary only, never admission inputs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "docs/south-africa-seven-pending-expert-2026-12-29.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_south_africa_review_is_explicitly_pending_and_exactly_scoped():
    review = read(REVIEW)
    assert review["classification_status"] == "proposed_not_approved"
    assert review["production_activation"] is False
    assert (review["country"], review["division"], review["provider_id"], review["provider_season"]) == (
        "ZA", 1, "l_1Kknkl", "2026/2027")
    clubs = review["clubs"]
    assert len(clubs) == len({c["team_id"] for c in clubs}) == len({c["club"] for c in clubs}) == 7
    assert {c["proposed_level"] for c in clubs} <= {"TOP1", "TOP2", "TOP3", "TOP4", "HORS TOP"}
    assert all(c["rationale"] for c in clubs)
    for club in clubs:
        assert [r["season_start"] for r in club["older_sporting"]] == list(range(2016, 2021))
        assert [r["season_start"] for r in club["recent"]] == list(range(2021, 2026))
        assert all(r["caf_listed_entry"] in (None, "CL", "CC") for r in club["recent"])
        for row in club["older_sporting"]:
            assert (row["division"] is None) == (row["rank"] is None)
    sekhukhune = next(c for c in clubs if c["club"] == "Sekhukhune United")
    assert all(r["rank"] is None for r in sekhukhune["older_sporting"][:4])
    assert [r["season_start"] for r in review["sources"]["caf"]] == list(range(2021, 2026))
    assert all(r["CL"].startswith("https://") and r["CC"].startswith("https://")
               for r in review["sources"]["caf"])


def test_recent_observations_reconcile_with_archived_tables_including_ties():
    review = read(REVIEW)
    sporting = {r["season_start"]: r for r in read(ROOT / review["sources"]["sporting_archive"])["seasons"]}
    market = {r["season_start"]: r for r in read(ROOT / review["sources"]["market_archive"])["observations"]}
    for club in review["clubs"]:
        for row in club["recent"]:
            year = row["season_start"]
            table = sporting[year]
            assert table["division"] == 1
            matches = [r for r in table["rows"] if r["club"] == club["sporting_name"]]
            assert len(matches) == 1 and matches[0]["rank"] == row["rank"]
            totals = market[year]["rows"]
            values = [value for name, value in totals if name == club["market_name"]]
            assert len(values) == 1
            value = values[0]
            assert row["market_eur_million"] == value
            assert row["market_rank_min"] == 1 + sum(v > value for _, v in totals)
            assert row["market_rank_max"] == sum(v >= value for _, v in totals)
