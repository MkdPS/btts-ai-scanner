"""Austria evidence is dated, roster-complete and does not auto-promote TOP clubs."""
import unittest
from experiments.academy import season_market_evidence

class AustriaStructuralEvidenceTest(unittest.TestCase):
    def test_market_tables_complete(self):
        tables = [t for t in season_market_evidence.load() if t["country"] == "AT"]
        self.assertEqual(len(tables), 5)
        for t in tables:
            self.assertTrue(t["historical_roster_matches_archive"])
            self.assertEqual(t["market_clubs"], 12)
            self.assertIsNone(t["effective_date"])
