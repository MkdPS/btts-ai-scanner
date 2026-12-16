import unittest

from scripts.sync_history import extract_goal_events


class GoalEventCacheQualityTests(unittest.TestCase):
    def test_valid_empty_event_list_is_preserved(self):
        self.assertEqual(extract_goal_events({"data": {"events": []}}), [])

    def test_missing_event_list_is_not_treated_as_zero_goals(self):
        self.assertIsNone(extract_goal_events({"data": {"status": "ok"}}))

    def test_goal_events_are_reduced_to_xg_free_fields(self):
        events = extract_goal_events({
            "data": {
                "events": [{
                    "event_type": "goal", "minute": 90, "minute_added": 2,
                    "team_id": "team-1", "xg": 0.9, "is_penalty": False,
                }]
            }
        })
        self.assertEqual(events, [{
            "event_type": "goal", "minute": 90, "minute_added": 2,
            "team_id": "team-1", "is_own_goal": False, "is_penalty": False,
        }])


if __name__ == "__main__":
    unittest.main()
