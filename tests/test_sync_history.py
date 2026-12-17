import unittest

from scripts.sync_history import (
    extract_goal_events, merge_competition_metadata, retain_domestic_match_archive,
)
from app.historical_stats import event_list_matches_score


class DomesticCompetitionArchiveTests(unittest.TestCase):
    def test_sparse_detail_metadata_does_not_erase_catalogue_country_or_name(self):
        merged = merge_competition_metadata(
            {"id": "league-1", "name": "National League", "country": "England"},
            {"name": None, "country": "", "season": "2026/2027"},
        )
        self.assertEqual(merged["name"], "National League")
        self.assertEqual(merged["country"], "England")
        self.assertEqual(merged["season"], "2026/2027")

    def test_positive_cup_flag_is_preserved_when_detail_flag_is_false(self):
        merged = merge_competition_metadata(
            {"id": "cup-1", "name": "National Cup", "country": "England", "is_cup": True},
            {"is_cup": False},
        )
        self.assertTrue(merged["is_cup"])


    def test_archive_pruning_keeps_only_classified_domestic_leagues(self):
        archive = {
            "league-match": {"league_id": "domestic", "score_home": 2, "score_away": 1},
            "cup-match": {"league_id": "cup", "score_home": 1, "score_away": 0},
            "unknown-match": {"score_home": 0, "score_away": 0},
        }
        filtered = retain_domestic_match_archive(archive, {"domestic"})
        self.assertEqual(list(filtered), ["league-match"])
        self.assertEqual(filtered["league-match"]["league_id"], "domestic")


class GoalEventCacheQualityTests(unittest.TestCase):
    def test_event_list_must_reconcile_with_final_score(self):
        self.assertTrue(event_list_matches_score([], 0, 0))
        self.assertTrue(event_list_matches_score([{"event_type": "goal"}], 1, 0))
        self.assertFalse(event_list_matches_score([{"event_type": "goal"}], 2, 0))
        self.assertFalse(event_list_matches_score([], 0, 1))


    def test_goal_events_normalize_provider_type_alias(self):
        events = extract_goal_events({
            "data": {
                "events": [{
                    "type": "Goal", "minute": 81, "team_id": "home",
                    "score_home": 1, "score_away": 0,
                }]
            }
        })
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "goal")
        self.assertTrue(event_list_matches_score(events, 1, 0))


    def test_goal_event_preserves_optional_provider_adjudication_metadata(self):
        events = extract_goal_events({
            "data": {
                "events": [{
                    "event_type": "goal", "minute": 74, "team_id": "home",
                    "detail": "Goal disallowed", "is_disallowed": True,
                    "status": "cancelled", "id": "provider-event-1",
                }]
            }
        })
        self.assertEqual(events[0]["detail"], "Goal disallowed")
        self.assertTrue(events[0]["is_disallowed"])
        self.assertEqual(events[0]["status"], "cancelled")
        self.assertEqual(events[0]["provider_event_id"], "provider-event-1")

    def test_valid_empty_event_list_is_preserved(self):
        self.assertEqual(extract_goal_events({"data": {"events": []}}), [])

    def test_missing_event_list_is_not_treated_as_zero_goals(self):
        self.assertIsNone(extract_goal_events({"data": {"status": "ok"}}))

    def test_goal_events_preserve_running_score_for_own_goal_attribution(self):
        events = extract_goal_events({
            "data": {
                "events": [{
                    "event_type": "Goal", "minute": 82, "minute_added": 0,
                    "team_id": "away", "score_home": 1, "score_away": 0,
                    "is_own_goal": True, "is_penalty": False,
                }]
            }
        })
        self.assertEqual(events[0]["score_home"], 1)
        self.assertEqual(events[0]["score_away"], 0)
        self.assertTrue(events[0]["is_own_goal"])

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
            "provider_event_id": None,
            "event_type": "goal", "minute": 90, "minute_added": 2,
            "team_id": "team-1", "score_home": None, "score_away": None,
            "is_own_goal": False, "is_penalty": False,
            "detail": None, "description": None, "comment": None,
            "status": None, "is_disallowed": None, "is_cancelled": None,
            "cancelled": None, "is_valid": None, "var_decision": None,
            "sequence": None,
        }])


if __name__ == "__main__":
    unittest.main()
