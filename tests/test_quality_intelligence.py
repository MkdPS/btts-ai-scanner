import unittest
from datetime import datetime, timezone

from app.quality_intelligence import (
    build_intelligence_report,
    freshness_status,
    league_reliability,
    odds_value_diagnostics,
    statistical_confidence,
)


class QualityIntelligenceTests(unittest.TestCase):
    def test_league_rate_is_shrunk_with_small_sample(self):
        report = league_reliability([{"league": "League A", "status": "won"}])
        self.assertEqual(report["League A"]["observed_success_rate"], 100.0)
        self.assertLess(report["League A"]["reliability_index"], 100.0)
        self.assertEqual(report["League A"]["evidence"], "limited")

    def test_pending_rows_do_not_enter_success_rate(self):
        report = build_intelligence_report({
            "selections": [
                {"scanner": "BTTS", "status": "won"},
                {"scanner": "BTTS", "status": "pending"},
            ]
        })
        self.assertEqual(report["strategy_comparison"]["BTTS"]["decided"], 1)
        self.assertEqual(report["strategy_comparison"]["BTTS"]["pending"], 1)

    def test_confidence_is_separate_from_score(self):
        self.assertEqual(statistical_confidence(20, 15, 8, 7)["index"], 35.0)

    def test_freshness(self):
        now = datetime(2026, 12, 16, tzinfo=timezone.utc)
        self.assertEqual(freshness_status(now.isoformat(), now)["status"], "fresh")
        self.assertEqual(freshness_status(None, now)["status"], "unknown")

    def test_odds_value_is_diagnostic_and_requires_real_odds(self):
        rows = [{"scanner": "BTTS", "match_id": "1", "score": 80, "decimal_odds": 2.0}]
        result = odds_value_diagnostics(rows)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["observations"][0]["raw_implied_probability_percent"], 50.0)
        self.assertEqual(result["observations"][0]["status"], "diagnostic_only")
        self.assertEqual(odds_value_diagnostics([{"scanner": "BTTS", "score": 80}])["count"], 0)

    def test_roi_requires_entry_odds(self):
        rows = [{
            "scanner": "BTTS",
            "status": "won",
            "decimal_odds": 2.0,
            "stake_units": 1,
        }]
        result = build_intelligence_report({"selections": rows})
        self.assertEqual(result["strategy_comparison"]["BTTS"]["roi_percent"], 100.0)

        missing_stake = build_intelligence_report({
            "selections": [{
                "scanner": "BTTS",
                "status": "won",
                "decimal_odds": 2.0,
            }]
        })
        self.assertIsNone(missing_stake["strategy_comparison"]["BTTS"]["roi_percent"])
        self.assertIsNone(result["strategy_comparison"]["First Half Goal"]["roi_percent"])


if __name__ == "__main__":
    unittest.main()
