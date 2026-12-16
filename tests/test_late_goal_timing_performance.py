import unittest

from scripts.update_performance import outcome, _summary


class LateGoalTimingSettlementTests(unittest.TestCase):
    def match(self):
        return {"data": {"status": "finished", "score_home": 1, "score_away": 1}}

    def entry(self):
        return {"scanner": "Late Goal Timing", "prediction_type": "live_timing", "minute": 90}

    def test_goal_in_stoppage_time_after_entry_wins(self):
        result = outcome(self.entry(), self.match(), {
            "events": [{"type": "goal", "minute": "90+2"}]
        })
        self.assertEqual(result["status"], "won")

    def test_goal_before_entry_does_not_win(self):
        result = outcome(self.entry(), self.match(), {
            "events": [{"type": "goal", "minute": 89}]
        })
        self.assertEqual(result["status"], "lost")

    def test_timing_strategy_has_separate_performance_summary(self):
        result = _summary([{"scanner": "Late Goal Timing", "status": "won", "decimal_odds": 2.0}])
        self.assertEqual(result["Late Goal Timing"]["won"], 1)
        self.assertEqual(result["Late Goal Timing"]["decided"], 1)


if __name__ == "__main__":
    unittest.main()
