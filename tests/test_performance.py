import unittest

from scripts.update_performance import outcome, score_pair


class PerformanceSettlementTests(unittest.TestCase):
    def test_pitchapi_top_level_score_fields_are_read(self):
        self.assertEqual(score_pair({
            "status": "finished",
            "score_home": 2,
            "score_away": 1,
        }), (2, 1))

    def test_nested_score_fields_are_read(self):
        self.assertEqual(score_pair({
            "status": "finished",
            "score": {"home": 0, "away": 0},
        }), (0, 0))

    def test_btts_uses_final_score(self):
        result = outcome(
            {"scanner": "BTTS"},
            {"data": {"status": "finished", "score_home": 1, "score_away": 2}},
            None,
        )
        self.assertEqual(result["status"], "won")

    def test_btts_zero_in_final_score_is_a_loss(self):
        result = outcome(
            {"scanner": "BTTS"},
            {"status": "finished", "score_home": 0, "score_away": 2},
            None,
        )
        self.assertEqual(result["status"], "lost")

    def test_first_half_includes_stoppage_time_at_45(self):
        result = outcome(
            {"scanner": "First Half Goal"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            {"data": {"events": [{"event_type": "goal", "minute": "45+2"}]}},
        )
        self.assertEqual(result["status"], "won")

    def test_late_goal_prematch_includes_minute_75(self):
        result = outcome(
            {"scanner": "Late Goal", "prediction_type": "pre_match"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            [{"event_type": "goal", "minute": 75}],
        )
        self.assertEqual(result["status"], "won")

    def test_live_late_goal_requires_goal_after_selection_minute(self):
        entry = {"scanner": "Late Goal", "prediction_type": "live_75_plus", "minute": 85}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        same_minute = outcome(entry, match, [{"event_type": "goal", "minute": 85}])
        after_minute = outcome(entry, match, [{"event_type": "goal", "minute": 86}])
        self.assertEqual(same_minute["status"], "lost")
        self.assertEqual(after_minute["status"], "won")

    def test_live_late_goal_in_stoppage_time_after_90_is_counted(self):
        entry = {"scanner": "Late Goal", "prediction_type": "live_75_plus", "minute": 90}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        result = outcome(
            entry,
            match,
            [{"event_type": "goal", "minute": 90, "minute_added": 2}],
        )
        self.assertEqual(result["status"], "won")
        self.assertEqual(result["goal_times"], [{"minute": 90, "minute_added": 2}])

    def test_missing_event_list_stays_unsettled(self):
        result = outcome(
            {"scanner": "Late Goal", "prediction_type": "pre_match"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            {"data": {"events_unavailable": True}},
        )
        self.assertIsNone(result)

    def test_unfinished_match_stays_pending(self):
        result = outcome(
            {"scanner": "BTTS"},
            {"status": "in_progress", "score_home": 1, "score_away": 1},
            None,
        )
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
