import unittest

from app.late_goal_timing_engine import TeamStats, calculate_late_goal_timing_score, timing_window_score


class LateGoalTimingEngineTests(unittest.TestCase):
    def setUp(self):
        self.home = TeamStats(90, 85, 90, 80, 90)
        self.away = TeamStats(88, 82, 85, 90, 88)

    def test_strong_live_candidate_can_reach_threshold(self):
        result = calculate_late_goal_timing_score(self.home, self.away, minute=87)
        self.assertTrue(result["eligible"])
        self.assertGreaterEqual(result["score"], 75)
        self.assertTrue(result["selected"])
        self.assertEqual(result["timing"], 14.25)

    def test_added_time_requires_official_total(self):
        result = calculate_late_goal_timing_score(self.home, self.away, minute=92)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["reason"], "official_added_time_unavailable")
        self.assertIsNone(result["score"])

    def test_added_time_remaining_changes_timing_window(self):
        points, remaining, reason = timing_window_score(90, stoppage_time_elapsed=2, stoppage_time_total=6)
        self.assertEqual(points, 100.0)
        self.assertEqual(remaining, 4)
        self.assertIsNone(reason)

    def test_expired_added_time_is_excluded(self):
        points, remaining, reason = timing_window_score(90, stoppage_time_elapsed=7, stoppage_time_total=6)
        self.assertIsNone(points)
        self.assertEqual(remaining, 0)
        self.assertEqual(reason, "added_time_expired")

    def test_before_75_is_not_eligible(self):
        result = calculate_late_goal_timing_score(self.home, self.away, minute=74)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["reason"], "before_late_goal_window")

    def test_invalid_stats_are_rejected(self):
        with self.assertRaises(ValueError):
            calculate_late_goal_timing_score(TeamStats(101, 80, 80, 80, 80), self.away, minute=85)


if __name__ == "__main__":
    unittest.main()
