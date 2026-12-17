import unittest

from app.recurrence_engine import build_global_recurrence


class GlobalRecurrenceTests(unittest.TestCase):
    def _cache(self, recent):
        return {
            "generated_at": "2026-12-17T00:00:00Z",
            "source": "PitchAPI",
            "leagues": {
                "league-1": {
                    "league_id": "league-1",
                    "league_name": "Test League",
                    "country": "Test",
                    "season": "2026/2027",
                    "teams": {
                        "team-1": {
                            "team_id": "team-1",
                            "team_name": "Team One",
                            "matches": len(recent),
                            "recent_matches": recent,
                        }
                    },
                }
            },
        }

    def test_recent_first_half_and_late_rates_are_separate(self):
        recent = []
        for index in range(10):
            recent.append({
                "date": f"2026-12-{17-index:02d}",
                "event_available": True,
                "first_half_scored": index < 8,
                "first_half_conceded": False,
                "first_half_involvement": index < 9,
                "late_goal_scored": index < 7,
                "late_goal_conceded": index == 0,
                "late_goal_involvement": index < 8,
            })
        result = build_global_recurrence(self._cache(recent))
        team = result["teams"][0]
        self.assertEqual(team["first_half"]["10"]["scored_rate"], 80.0)
        self.assertEqual(team["first_half"]["10"]["involvement_rate"], 90.0)
        self.assertEqual(team["late_goal"]["10"]["scored_rate"], 70.0)
        self.assertTrue(team["first_half"]["10"]["eligible"])

    def test_missing_event_history_is_not_counted_as_zero(self):
        recent = [
            {"date": f"2026-12-{17-index:02d}", "event_available": index < 7,
             "first_half_scored": True if index < 7 else None,
             "first_half_conceded": False if index < 7 else None,
             "first_half_involvement": True if index < 7 else None,
             "late_goal_scored": False if index < 7 else None,
             "late_goal_conceded": False if index < 7 else None,
             "late_goal_involvement": False if index < 7 else None}
            for index in range(10)
        ]
        result = build_global_recurrence(self._cache(recent))
        metrics = result["teams"][0]["first_half"]["10"]
        self.assertEqual(metrics["sample_matches"], 7)
        self.assertEqual(metrics["scored_rate"], 100.0)
        self.assertFalse(metrics["eligible"])
        self.assertEqual(metrics["coverage_percent"], 70.0)

    def test_twenty_match_window_requires_fifteen_verified_events(self):
        recent = [
            {"date": f"2026-{12 if index < 17 else 11:02d}-{17-index if index < 17 else 30-index:02d}",
             "event_available": True, "first_half_scored": False,
             "first_half_conceded": False, "first_half_involvement": False,
             "late_goal_scored": False, "late_goal_conceded": False,
             "late_goal_involvement": False}
            for index in range(20)
        ]
        result = build_global_recurrence(self._cache(recent))
        self.assertTrue(result["teams"][0]["first_half"]["20"]["eligible"])

    def test_old_cache_without_recent_history_is_reported(self):
        cache = self._cache([])
        del cache["leagues"]["league-1"]["teams"]["team-1"]["recent_matches"]
        result = build_global_recurrence(cache)
        self.assertEqual(result["teams_missing_recent_history"], 1)
        self.assertEqual(result["teams_count"], 0)


if __name__ == "__main__":
    unittest.main()
