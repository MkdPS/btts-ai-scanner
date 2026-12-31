"""Cymru Premier: archive only available seasons; missing 2021 stays missing."""
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory

class WalesMarketEvidenceTests(unittest.TestCase):
    def test_exact_four_rosters_and_no_invented_fifth_year(self):
        tables=[t for t in market.load() if (t["country"],t["division"])==("WA",1)]
        self.assertEqual([t["season_start"] for t in tables],[2022,2023,2024,2025])
        self.assertTrue(all(t["market_clubs"]==12 and t["historical_roster_matches_archive"]
                            and not t["missing_clubs"] and not t["extra_clubs"] for t in tables))
        self.assertTrue(all(t["effective_date"] is None and not t["dated_relative_certified"] for t in tables))
        scope={"rows":[dict(country="WA",division=1,provider_id=None,status="alternative_source_required")]}
        old=inventory.summarize(market.ROOT,scope,[],"2026-12-30")["leagues"][0]
        new=inventory.summarize(market.ROOT,scope,[],"2026-12-31")["leagues"][0]
        self.assertTrue(all(not c["comparable_market_years"] for c in old["clubs"]))
        self.assertEqual(sum(len(c["comparable_market_years"])==4 for c in new["clubs"]),6)
        self.assertEqual(new["clubs_with_five_comparable_market_seasons"],0)
        for c in new["clubs"]:
            self.assertIn(2021,c["missing_comparable_market_years"])
            self.assertIsNone(c["provider_binding"])
            self.assertIsNone(c["classification"])
            self.assertFalse(c["match_admission"])

    def test_unknown_club_blocks_comparative_rank(self):
        data=json.loads((market.ROOT/"docs/wales-transfermarkt-season-totals-2026-12-31.json").read_text())
        sporting=json.loads((market.ROOT/"experiments/academy/wales_d1_sporting_history.json").read_text())
        data["observations"][0]["rows"][0][0]="Unverified club"
        table=market.compare(data,sporting)[0]
        self.assertFalse(table["historical_roster_matches_archive"])
        self.assertTrue(all(r["rank_min"] is None and r["rank_max"] is None for r in table["rows"]))
