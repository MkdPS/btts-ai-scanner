import unittest

from scripts.update_performance import outcome


class LateGoalSettlementTests(unittest.TestCase):
    def test_pre_match_pick_wins_on_goal_in_75th_minute(self):
        entry = {"scanner": "Late Goal", "prediction_type": "pre_match"}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        events = {"events": [{"event_type": "goal", "minute": 75}]}
        result = outcome(entry, match, events)
        self.assertIsNotNone(result)
        self.assertEqual(result["status"], "won")

    def test_pre_match_pick_loses_without_goal_from_75th_minute(self):
        entry = {"scanner": "Late Goal", "prediction_type": "pre_match"}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        events = {"events": [{"event_type": "goal", "minute": 74}]}
        result = outcome(entry, match, events)
        self.assertIsNotNone(result)
        self.assertEqual(result["status"], "lost")

    def test_live_pick_only_counts_goals_after_selection_minute(self):
        entry = {"scanner": "Late Goal", "prediction_type": "live_75_plus", "minute": 80}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        at_selection_minute = {"events": [{"event_type": "goal", "minute": 80}]}
        after_selection_minute = {"events": [{"event_type": "goal", "minute": 81}]}
        self.assertEqual(outcome(entry, match, at_selection_minute)["status"], "lost")
        self.assertEqual(outcome(entry, match, after_selection_minute)["status"], "won")


if __name__ == "__main__":
    unittest.main()
