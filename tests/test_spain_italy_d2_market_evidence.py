import copy
import json
import unittest

from experiments.academy.season_market_evidence import ROOT, compare, load
from experiments.academy.structural_dossiers_v3 import dossier, load as load_dossiers


class SpainItalyD2MarketTests(unittest.TestCase):
    def datasets(self, name):
        return (
            json.loads((ROOT / f"docs/{name}-d2-transfermarkt-season-totals-2026-12-30.json").read_text()),
            json.loads((ROOT / f"experiments/academy/{name}_sporting_history.json").read_text()),
        )

    def test_completed_rosters(self):
        for country, n in (("ES", 22), ("IT", 20)):
            tables = [t for t in load() if (t["country"], t["division"]) == (country, 2)]
            self.assertEqual([t["season_start"] for t in tables], list(range(2021, 2026)))
            self.assertEqual([t["market_clubs"] for t in tables], [n]*5)
            self.assertTrue(all(t["historical_roster_matches_archive"] for t in tables))
            self.assertTrue(all(t["effective_date"] is None and not t["dated_relative_certified"] for t in tables))

    def test_requires_exact_complete_independent_table(self):
        for name in ("spain", "italy"):
            original, history = self.datasets(name)
            for reason in ("roster", "played", "source", "duplicate_rank"):
                archive, sporting = copy.deepcopy(original), copy.deepcopy(history)
                season = next(t for t in sporting["seasons"] if t["division"] == 2 and t["season_start"] == 2021)
                if reason == "roster":
                    archive["observations"][0]["rows"].pop()
                elif reason == "played":
                    season["rows"][0]["played"] -= 1
                elif reason == "source":
                    season["source_url"] = "https://example.com/table"
                else:
                    season["rows"][0]["rank"] = season["rows"][1]["rank"]
                t = compare(archive, sporting)[0]
                self.assertFalse(t["historical_roster_matches_archive"], reason)
                self.assertTrue(all(r["rank_min"] is None for r in t["rows"]))

    def test_review_ready_only_and_source_cutoff(self):
        ds = load_dossiers()
        for club in ("Eibar", "Burgos CF", "Sporting Gijón"):
            d = dossier("ES", 2, club, "2026/2027", "2026-12-30", ds)
            self.assertTrue(d["final_rank_market_review_ready"])
            self.assertFalse(d["certified"])
            if club == "Burgos CF":
                self.assertEqual(d["ordinary_opponent_profile"]["classification"], "HORS_TOP")
                self.assertFalse(d["ordinary_opponent_profile"]["match_admission"])
            else:
                self.assertIsNone(d["ordinary_opponent_profile"])
            self.assertFalse(dossier("ES", 2, club, "2026/2027", "2026-12-29", ds)["final_rank_market_review_ready"])
        d = dossier("IT", 2, "Palermo", "2026/2027", "2026-12-30", ds)
        self.assertEqual(d["comparable_season_market_years"], [2022, 2023, 2024, 2025])
        self.assertFalse(d["final_rank_market_review_ready"])
        self.assertFalse(d["certified"])
        # Reserve and first team are not the same identity.
        d = dossier("ES", 2, "Real Sociedad B", "2026/2027", "2026-12-30", ds)
        self.assertEqual(d["comparable_season_market_years"], [2021, 2025])
        self.assertFalse(d["certified"])
        self.assertEqual(dossier("ES", 2, "Real Sociedad", "2026/2027", "2026-12-30", ds)["comparable_season_market_years"], [])
