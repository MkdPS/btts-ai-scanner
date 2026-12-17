import unittest
from unittest.mock import patch

from app.recurrence_engine import build_recurrence_fixtures


class RecurrenceConcordanceThresholdTests(unittest.TestCase):
    def test_only_fixtures_at_or_above_70_are_returned(self):
        cache = {"leagues": {"league-1": {"teams": {}}}}
        profiles = {
            ("league-1", "home-1"): ({"id": "home-1"}, []),
            ("league-1", "away-1"): ({"id": "away-1"}, []),
            ("league-1", "home-2"): ({"id": "home-2"}, []),
            ("league-1", "away-2"): ({"id": "away-2"}, []),
        }
        matches = [
            {
                "id": "qualifies",
                "league": {"id": "league-1", "name": "Test League"},
                "home_team": {"id": "home-1", "name": "Home 1"},
                "away_team": {"id": "away-1", "name": "Away 1"},
            },
            {
                "id": "below",
                "league": {"id": "league-1", "name": "Test League"},
                "home_team": {"id": "home-2", "name": "Home 2"},
                "away_team": {"id": "away-2", "name": "Away 2"},
            },
        ]
        metrics = [
            # Fixture 1: (80 + 60) / 2 = 70.0, exactly at the threshold.
            {"scored_rate": 80, "conceded_rate": 60, "sample_matches": 10, "coverage_percent": 100, "scope": "home"},
            {"scored_rate": 60, "conceded_rate": 60, "sample_matches": 10, "coverage_percent": 100, "scope": "away"},
            # Fixture 2: (79 + 60) / 2 = 69.5, below the threshold.
            {"scored_rate": 79, "conceded_rate": 60, "sample_matches": 10, "coverage_percent": 100, "scope": "home"},
            {"scored_rate": 60, "conceded_rate": 60, "sample_matches": 10, "coverage_percent": 100, "scope": "away"},
        ]
        with patch("app.recurrence_engine._team_profiles", return_value=profiles), patch(
            "app.recurrence_engine._best_team_metrics", side_effect=metrics
        ):
            result = build_recurrence_fixtures(matches, cache, market="first_half", window=10, metric="scored_rate")

        self.assertEqual(result["minimum_concordance_index"], 70.0)
        self.assertEqual(result["candidates_count"], 1)
        self.assertEqual(result["fixtures_below_threshold"], 1)
        self.assertEqual([row["match_id"] for row in result["fixtures"]], ["qualifies"])
        self.assertEqual(result["fixtures"][0]["concordance_index"], 70.0)


if __name__ == "__main__":
    unittest.main()
