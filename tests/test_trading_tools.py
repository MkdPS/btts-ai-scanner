import unittest
from app.trading_tools import build_journal, go_no_go

class TradingToolsTests(unittest.TestCase):
    def test_journal_does_not_invent_entry_odds_or_roi(self):
        row = build_journal({"selections":[{"match_id":"1","status":"won"}]})[0]
        self.assertIsNone(row["entry_odds"])
        self.assertIsNone(row["net_units"])
    def test_go_no_go_blocks_under_threshold(self):
        result = go_no_go({"scanners":{"BTTS":{"score":74,"selected":False}},
                           "data_quality":{"score":90}}, "BTTS")
        self.assertEqual(result["status"], "NO_GO")
    def test_go_with_warnings_is_not_guarantee(self):
        result = go_no_go({"scanners":{"BTTS":{"score":80,"selected":True,
                            "signal_conflicts":["Contradiction"]}},
                           "data_quality":{"score":85,"flags":[]}}, "BTTS")
        self.assertEqual(result["status"], "GO_WITH_WARNINGS")
        self.assertIn("garantie", result["disclaimer"])

if __name__ == "__main__":
    unittest.main()
