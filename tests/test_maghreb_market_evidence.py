"""New Maghreb documentary market coverage, no production classification."""
import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory


class MaghrebMarketTests(unittest.TestCase):
    def test_exact_five_complete_seasons(self):
        tables=market.load()
        for country,sizes in (("MA",[16]*5),("DZ",[18,16,16,16,16])):
            with self.subTest(country=country):
                selected=[t for t in tables if (t["country"],t["division"])==(country,1)]
                self.assertEqual([t["season_start"] for t in selected],list(range(2021,2026)))
                self.assertEqual([t["market_clubs"] for t in selected],sizes)
                self.assertTrue(all(t["historical_roster_matches_archive"] and
                                    not t["missing_clubs"] and not t["extra_clubs"] for t in selected))
                self.assertTrue(all(t["effective_date"] is None and not t["dated_relative_certified"]
                                    for t in selected))
                self.assertTrue(all(len(t["rows"])==n for t,n in zip(selected,sizes)))

    def test_inventory_cutoff_and_new_documentary_profiles_never_admit(self):
        scope={"rows":[dict(country=c,division=1,provider_id=None,status="alternative_source_required")
                       for c in ("MA","DZ")]}
        old=inventory.summarize(market.ROOT,scope,[],"2026-12-30")
        new=inventory.summarize(market.ROOT,scope,[],"2026-12-31")
        self.assertEqual(old["clubs_with_five_comparable_market_seasons"],0)
        self.assertEqual(new["clubs_with_five_comparable_market_seasons"],17)
        self.assertEqual(new["documented_clubs"],32)
        for league in new["leagues"]:
            self.assertFalse(league["production_activation"])
            for c in league["clubs"]:
                self.assertIsNone(c["provider_binding"])
                self.assertIsNone(c["classification"])
                self.assertFalse(c["match_admission"])

    def test_incomplete_market_membership_never_assigns_relative_rank(self):
        data=json.loads((market.ROOT/"docs/morocco-transfermarkt-season-totals-2026-12-31.json").read_text())
        sporting=json.loads((market.ROOT/"experiments/academy/morocco_d1_sporting_history.json").read_text())
        data["observations"][0]["rows"].pop()
        results=market.compare(data,sporting)
        self.assertFalse(results[0]["historical_roster_matches_archive"])
        self.assertTrue(all(r["rank_min"] is None and r["rank_max"] is None for r in results[0]["rows"]))
