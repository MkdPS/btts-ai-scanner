import copy
import json
import unittest

from experiments.academy.season_market_evidence import ROOT, compare, load
from experiments.academy.structural_dossiers_v3 import dossier, load as load_dossiers


class EnglandD2MarketTests(unittest.TestCase):
    def setUp(self):
        self.archive = json.loads((ROOT / "docs/england-d2-transfermarkt-season-totals-2026-12-29.json").read_text())
        self.sporting = json.loads((ROOT / "experiments/academy/england_sporting_history.json").read_text())

    def test_complete_comparative_rosters(self):
        tables = [t for t in load() if (t["country"], t["division"]) == ("EN", 2)]
        self.assertEqual([t["season_start"] for t in tables], list(range(2021, 2026)))
        for t in tables:
            self.assertEqual(t["market_clubs"], 24)
            self.assertTrue(t["historical_roster_matches_archive"])
            self.assertIsNone(t["effective_date"])
            self.assertFalse(t["dated_relative_certified"])

    def test_incomplete_or_wrong_roster_disables_ranks(self):
        for change in ("missing", "incomplete", "wrong_division"):
            archive, sporting = copy.deepcopy(self.archive), copy.deepcopy(self.sporting)
            if change == "missing":
                archive["observations"][0]["rows"].pop()
            else:
                season = next(t for t in sporting["seasons"] if t["division"] == 2 and t["season_start"] == 2021)
                if change == "incomplete":
                    season["rows"][0]["played"] = 45
                else:
                    season["division"] = 1
            t = compare(archive, sporting)[0]
            self.assertFalse(t["historical_roster_matches_archive"])
            self.assertTrue(all(r["rank_min"] is None for r in t["rows"]))

    def test_documentary_only_and_no_future_leak(self):
        ds = load_dossiers()
        d = dossier("EN", 2, "Middlesbrough", "2026/2027", "2026-12-29", ds)
        self.assertEqual(d["comparable_season_market_years"], list(range(2021, 2026)))
        self.assertEqual([r["rank_min"] for r in d["season_market_comparisons"]], [7, 5, 5, 6, 5])
        self.assertTrue(d["final_rank_market_review_ready"])
        self.assertFalse(d["certified"])
        self.assertIsNone(d["ordinary_opponent_profile"])
        self.assertFalse(dossier("EN", 2, "Middlesbrough", "2026/2027", "2026-12-28", ds)["final_rank_market_review_ready"])
        self.assertFalse(dossier("EN", 1, "Middlesbrough", "2026/2027", "2026-12-29", ds)["final_rank_market_review_ready"])
        self.assertFalse(dossier("EN", 2, "Burnley", "2026/2027", "2026-12-29", ds)["final_rank_market_review_ready"])
