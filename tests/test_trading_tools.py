import unittest
from app.trading_tools import build_journal, go_no_go, simulate_trade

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
    def test_back_then_lay_green_up(self):
        result = simulate_trade("BACK", 2.0, 10.0, 1.5, 5.0)
        self.assertEqual(result["hedge_stake"], 13.33)
        self.assertAlmostEqual(result["net_greened_pnl"], 3.17, places=2)
        self.assertFalse(result.get("real_order_sent", False))
    def test_reject_invalid_trade(self):
        with self.assertRaises(ValueError):
            simulate_trade("LAY", 1.0, 10, 2.0)

if __name__ == "__main__":
    unittest.main()
