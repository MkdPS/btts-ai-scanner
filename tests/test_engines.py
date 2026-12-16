import math
import unittest

from app.engine import btts_probability
from app.first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from app.late_goal_engine import TeamStats, calculate_late_goal_score


class BttsEngineTests(unittest.TestCase):
    def test_probability_is_bounded_and_finite(self):
        result = btts_probability(2.0, 1.0, 1.5, 1.2, 1.4)
        self.assertTrue(math.isfinite(result))
        self.assertGreaterEqual(result, 0)
        self.assertLessEqual(result, 100)

    def test_rejects_non_finite_and_boolean_inputs(self):
        for invalid in (float("nan"), float("inf"), True):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    btts_probability(invalid, 1, 1, 1, 1)


class WeightedScannerTests(unittest.TestCase):
    def test_first_half_score_reaches_100_only_for_all_maximum_inputs(self):
        team = FirstHalfTeamStats(100, 100, 100, 100, 100, 100)
        result = calculate_first_half_score(team, team)
        self.assertEqual(result["score"], 100)
        self.assertTrue(result["selected"])

    def test_first_half_rejects_nan(self):
        team = FirstHalfTeamStats(float("nan"), 50, 50, 50, 50, 50)
        valid = FirstHalfTeamStats(50, 50, 50, 50, 50, 50)
        with self.assertRaises(ValueError):
            calculate_first_half_score(team, valid)

    def test_late_goal_score_reaches_100_only_for_all_maximum_inputs(self):
        team = TeamStats(100, 100, 100, 100, 100, 100)
        result = calculate_late_goal_score(team, team)
        self.assertEqual(result["score"], 100)
        self.assertTrue(result["selected"])

    def test_late_goal_rejects_infinite_values(self):
        team = TeamStats(float("inf"), 50, 50, 50, 50, 50)
        valid = TeamStats(50, 50, 50, 50, 50, 50)
        with self.assertRaises(ValueError):
            calculate_late_goal_score(team, valid)


if __name__ == "__main__":
    unittest.main()
