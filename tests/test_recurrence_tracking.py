import unittest

from scripts.update_recurrence_tracking import has_valid_concordance
from app.recurrence_tracking import merge_detections, settle_detections, summarize_tracking


class RecurrenceTrackingTests(unittest.TestCase):
    def _fixture(self, market="first_half"):
        return {
            "match_id": "match-1", "market": market, "window": 10,
            "metric": "scored_rate", "home_team": "Home", "away_team": "Away",
            "concordance_index": 82.5, "home_team_rate": 80.0, "away_team_rate": 70.0,
            "dominant_signal": "Équipe à domicile",
        }

    def test_detection_is_frozen_and_not_duplicated(self):
        first = merge_detections(None, [self._fixture()], "2026-12-17T10:00:00Z")
        second = merge_detections(first, [{**self._fixture(), "concordance_index": 99.0}], "2026-12-17T11:00:00Z")
        self.assertEqual(len(second["selections"]), 1)
        self.assertEqual(second["selections"][0]["concordance_index"], 82.5)
        self.assertEqual(second["selections"][0]["detected_at"], "2026-12-17T10:00:00+00:00")


    def test_postponed_fixture_kickoff_updates_without_changing_original_signal(self):
        first = merge_detections(None, [self._fixture()], "2026-12-17T10:00:00Z")
        first["selections"][0]["kickoff_time_utc"] = "2026-12-18T18:00:00Z"
        moved = merge_detections(first, [{
            **self._fixture(),
            "kickoff_time_utc": "2026-12-20T18:00:00Z",
            "concordance_index": 99.0,
        }], "2026-12-17T11:00:00Z")
        self.assertEqual(len(moved["selections"]), 1)
        self.assertEqual(moved["selections"][0]["kickoff_time_utc"], "2026-12-20T18:00:00Z")
        self.assertEqual(moved["selections"][0]["concordance_index"], 82.5)

    def test_first_half_success_requires_verified_goal_event(self):
        database = merge_detections(None, [self._fixture()])
        archive = {"match-1": {
            "status": "played", "score_home": 1, "score_away": 0,
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
        }}
        events = {"match-1": [{
            "event_type": "goal", "minute": 32, "team_id": "h",
            "score_home": 0, "score_away": 0,
        }]}
        settled = settle_detections(database, archive, events, "2026-12-17T12:00:00Z")
        row = settled["selections"][0]
        self.assertEqual(row["status"], "won")
        self.assertEqual(row["outcome"], "yes")
        self.assertEqual(row["result_score"], "1-0")

    def test_late_goal_without_late_event_is_a_loss(self):
        database = merge_detections(None, [self._fixture("late_goal")])
        archive = {"match-1": {
            "status": "finished", "score_home": 1, "score_away": 0,
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
        }}
        events = {"match-1": [{
            "event_type": "goal", "minute": 34, "team_id": "h",
            "score_home": 0, "score_away": 0,
        }]}
        settled = settle_detections(database, archive, events)
        self.assertEqual(settled["selections"][0]["status"], "lost")

    def test_missing_or_unreconciled_events_are_not_losses(self):
        database = merge_detections(None, [self._fixture()])
        archive = {"match-1": {
            "status": "finished", "score_home": 1, "score_away": 0,
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
        }}
        waiting = settle_detections(database, archive, {})
        self.assertEqual(waiting["selections"][0]["status"], "awaiting_verification")
        bad_events = {"match-1": [{
            "event_type": "goal", "minute": 34, "team_id": "h",
            "score_home": 0, "score_away": 0,
        }, {
            "event_type": "goal", "minute": 40, "team_id": "h",
            "score_home": 0, "score_away": 1,
        }]}
        still_waiting = settle_detections(database, archive, bad_events)
        self.assertEqual(still_waiting["selections"][0]["status"], "awaiting_verification")


    def test_scored_signal_is_checked_against_the_dominant_team(self):
        fixture = {**self._fixture(), "dominant_signal": "Équipe à l'extérieur"}
        database = merge_detections(None, [fixture])
        archive = {"match-1": {
            "status": "finished", "score_home": 1, "score_away": 0,
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
        }}
        events = {"match-1": [{
            "event_type": "goal", "minute": 22, "team_id": "h",
            "score_home": 0, "score_away": 0,
        }]}
        settled = settle_detections(database, archive, events)
        self.assertEqual(settled["selections"][0]["status"], "lost")

    def test_unattributed_goal_anywhere_withholds_team_specific_settlement(self):
        database = merge_detections(None, [self._fixture()])
        archive = {"match-1": {
            "status": "finished", "score_home": 1, "score_away": 1,
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
        }}
        events = {"match-1": [
            {"event_type": "goal", "minute": 22, "team_id": "h"},
            {"event_type": "goal", "minute": 82},
        ]}
        settled = settle_detections(database, archive, events)
        self.assertEqual(settled["selections"][0]["status"], "awaiting_verification")
        self.assertIn("cannot be attributed", settled["selections"][0]["result_reason"])

    def test_unknown_goal_minute_is_not_misclassified_as_a_loss(self):
        database = merge_detections(None, [self._fixture()])
        archive = {"match-1": {
            "status": "finished", "score_home": 1, "score_away": 0,
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
        }}
        events = {"match-1": [{
            "event_type": "goal", "team_id": "h",
            "score_home": 0, "score_away": 0,
        }]}
        settled = settle_detections(database, archive, events)
        self.assertEqual(settled["selections"][0]["status"], "awaiting_verification")

    def test_pending_and_unverified_rows_are_excluded_from_rate(self):
        database = merge_detections(None, [self._fixture()])
        database["selections"].extend([
            {"market": "first_half", "status": "won"},
            {"market": "first_half", "status": "lost"},
            {"market": "first_half", "status": "awaiting_verification"},
        ])
        summary = summarize_tracking(database)["summary"]["first_half"]
        self.assertEqual(summary["settled"], 2)
        self.assertEqual(summary["success_rate"], 50.0)
        self.assertEqual(summary["pending"], 1)
        self.assertEqual(summary["awaiting_verification"], 1)


class RecurrenceInputValidationTests(unittest.TestCase):
    def test_valid_concordance_keeps_scores_below_display_floor_for_unbiased_history(self):
        self.assertTrue(has_valid_concordance({"concordance_index": 42.0}))
        self.assertTrue(has_valid_concordance({"concordance_index": 70.0}))
        self.assertTrue(has_valid_concordance({"concordance_index": 100.0}))

    def test_malformed_or_out_of_range_concordance_is_ignored_safely(self):
        for value in (None, "not-a-score", -0.1, 100.1, float("nan"), float("inf")):
            with self.subTest(value=value):
                self.assertFalse(has_valid_concordance({"concordance_index": value}))
        self.assertFalse(has_valid_concordance(None))


if __name__ == "__main__":
    unittest.main()
