import unittest

from scripts.backtest import event_sample_counts, goal_flags, parse_date


class BacktestSafetyTests(unittest.TestCase):
    def test_goal_flags_include_first_half_and_late_periods(self):
        flags = goal_flags([
            {"event_type": "goal", "minute": 45, "minute_added": 2},
            {"event_type": "goal", "minute": 88, "minute_added": 0},
        ])
        self.assertEqual(flags, {"first_half": True, "late_goal": True})

    def test_empty_event_list_is_valid_no_goal_history(self):
        self.assertEqual(goal_flags([]), {"first_half": False, "late_goal": False})

    def test_missing_event_list_is_not_treated_as_no_goals(self):
        self.assertIsNone(goal_flags(None))

    def test_date_parser_handles_utc_and_rejects_bad_values(self):
        self.assertIsNotNone(parse_date("2026-12-16T18:00:00Z"))
        self.assertIsNone(parse_date("unknown"))

    def test_event_samples_count_home_and_away_venues(self):
        matches = [
            {"match_id": "1", "home_team_id": "A", "away_team_id": "B"},
            {"match_id": "2", "home_team_id": "C", "away_team_id": "A"},
        ]
        total, home, away = event_sample_counts(matches, {"1": [], "2": []}, "A")
        self.assertEqual((total, home, away), (2, 1, 1))


if __name__ == "__main__":
    unittest.main()
