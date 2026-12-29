import copy
import json
import unittest

from experiments.academy.season_market_evidence import ROOT, compare, load
from experiments.academy.structural_dossiers_v3 import dossier, load as load_dossiers


class FranceGermanyD2MarketTests(unittest.TestCase):
    def datasets(self, name):
        return (
            json.loads((ROOT / f"docs/{name}-d2-transfermarkt-season-totals-2026-12-29.json").read_text()),
            json.loads((ROOT / f"experiments/academy/{name}_sporting_history.json").read_text()),
        )

    def test_completed_rosters(self):
        for country, sizes in (("FR", [20, 20, 20, 18, 18]), ("DE", [18]*5)):
            tables = [t for t in load() if (t["country"], t["division"]) == (country, 2)]
            self.assertEqual([t["season_start"] for t in tables], list(range(2021, 2026)))
            self.assertEqual([t["market_clubs"] for t in tables], sizes)
            self.assertTrue(all(t["historical_roster_matches_archive"] for t in tables))
            self.assertTrue(all(t["effective_date"] is None and not t["dated_relative_certified"] for t in tables))

    def test_full_source_contract(self):
        for name in ("france", "germany"):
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

    def test_seven_complete_clubs_and_no_activation(self):
        ds = load_dossiers()
        for country, clubs in (("FR", ("Grenoble", "Rodez", "Guingamp", "Pau")),
                               ("DE", ("Karlsruher SC", "Hannover 96", "1. FC Nürnberg"))):
            for club in clubs:
                d = dossier(country, 2, club, "2026/2027", "2026-12-29", ds)
                self.assertTrue(d["final_rank_market_review_ready"], club)
                self.assertFalse(d["certified"])
                self.assertIsNone(d["ordinary_opponent_profile"])
                self.assertFalse(dossier(country, 2, club, "2026/2027", "2026-12-28", ds)["final_rank_market_review_ready"])
        self.assertFalse(dossier("FR", 2, "Annecy FC", "2026/2027", "2026-12-29", ds)["final_rank_market_review_ready"])
        self.assertFalse(dossier("DE", 2, "FC Heidenheim", "2026/2027", "2026-12-29", ds)["final_rank_market_review_ready"])
        # Equal values share their rank interval instead of arbitrary order.
        tied = next(t for t in load() if (t["country"], t["division"], t["season_start"]) == ("FR", 2, 2023))
        rows = [r for r in tied["rows"] if r["club"] in ("Rodez", "Dunkerque")]
        self.assertEqual([(r["rank_min"], r["rank_max"]) for r in rows], [(12, 13), (12, 13)])
