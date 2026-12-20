import unittest

from datetime import datetime, timedelta, timezone
from app.scan_service import _is_prematch_candidate, _observed_live_score, SCAN_NOTE, _kickoff_fields, _live_minute, _data_quality, _form_conflicts, _is_late_goal_candidate





class ScannerExplanationTests(unittest.TestCase):
    def test_late_goal_is_described_as_live_only_and_scan_cadence_is_transparent(self):
        self.assertIn("strictement en direct", SCAN_NOTE)
        self.assertIn("jamais évalué avant match", SCAN_NOTE)
        self.assertIn("30 minutes", SCAN_NOTE)
        self.assertIn("surveillance continue", SCAN_NOTE)


class LateGoalEligibilityTests(unittest.TestCase):
    def test_upcoming_fixture_is_never_a_late_goal_candidate(self):
        self.assertFalse(_is_late_goal_candidate("scheduled", 0))
        self.assertFalse(_is_late_goal_candidate("not_started", None))

    def test_live_match_before_minute_75_is_not_eligible(self):
        self.assertFalse(_is_late_goal_candidate("started", 74))
        self.assertFalse(_is_late_goal_candidate("second_half", 74))

    def test_live_match_from_minute_75_is_eligible(self):
        self.assertTrue(_is_late_goal_candidate("started", 75))
        self.assertTrue(_is_late_goal_candidate("second_half", 90))

    def test_unknown_minute_is_not_eligible_even_if_live(self):
        self.assertFalse(_is_late_goal_candidate("in_progress", None))


class DataQualityTests(unittest.TestCase):
    def test_quality_is_separate_from_prediction_score(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        result = _data_quality(
            {"matches": 12, "home": {"matches": 6}},
            {"matches": 11, "away": {"matches": 5}},
            {"events_complete": True, "event_coverage_percent": 100},
            now,
        )
        self.assertEqual(result["level"], "high")
        self.assertFalse(result["used_to_change_prediction_score"])
        self.assertEqual(result["flags"], [])

    def test_missing_event_history_is_flagged(self):
        result = _data_quality(
            {"matches": 8, "home": {"matches": 3}},
            {"matches": 9, "away": {"matches": 4}},
            {"events_complete": False, "event_coverage_percent": 0},
            None,
        )
        self.assertIn("Historique des événements incomplet.", result["flags"])
        self.assertEqual(result["level"], "low")

    def test_incomplete_event_history_can_never_show_perfect_quality(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        result = _data_quality(
            {"matches": 12, "home": {"matches": 6}},
            {"matches": 11, "away": {"matches": 5}},
            {"events_complete": False, "event_coverage_percent": 99.25},
            now,
        )
        self.assertEqual(result["score"], 99)
        self.assertIn("Historique des événements incomplet.", result["flags"])

    def test_partial_component_is_not_rounded_up_to_perfect_quality(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        result = _data_quality(
            {"matches": 12, "home": {"matches": 6}},
            {"matches": 11, "away": {"matches": 5}},
            {"events_complete": True, "event_coverage_percent": 99.99},
            now,
        )
        self.assertEqual(result["score"], 99)
        self.assertIn("Historique des événements incomplet.", result["flags"])

    def test_season_recent_form_disagreement_is_flagged(self):
        self.assertTrue(_form_conflicts({"scored_rate": 80, "last5_form": 20}))
        self.assertFalse(_form_conflicts({"scored_rate": 55, "last5_form": 45}))


class KickoffFieldTests(unittest.TestCase):
    def test_uses_time_utc_when_date_is_missing(self):
        result = _kickoff_fields({
            "date": None,
            "time_utc": "2026-12-17T19:45:00Z",
        })
        self.assertEqual(result["date"], "2026-12-17")
        self.assertEqual(result["kickoff_time_utc"], "2026-12-17T19:45:00Z")
        self.assertFalse(result["date_missing_from_provider"])
        self.assertEqual(result["date_source"], "time_utc")

    def test_preserves_provider_date_and_kickoff_time(self):
        result = _kickoff_fields({
            "date": "2026-12-17",
            "time_utc": "2026-12-17T19:45:00Z",
        })
        self.assertEqual(result["date"], "2026-12-17")
        self.assertEqual(result["date_source"], "date")
        self.assertEqual(result["kickoff_datetime_utc"], "2026-12-17T19:45:00Z")

    def test_does_not_invent_date_when_both_fields_are_missing(self):
        result = _kickoff_fields({})
        self.assertIsNone(result["date"])
        self.assertTrue(result["date_missing_from_provider"])
        self.assertIsNone(result["date_source"])


class LiveMinuteTests(unittest.TestCase):
    def test_reads_minute_from_live_clock_object(self):
        self.assertEqual(
            _live_minute({"data": {"clock": {"minute": 78}}}, {}),
            78,
        )

    def test_reads_stoppage_time_clock_string(self):
        self.assertEqual(
            _live_minute({"clock": "90+4"}, {}),
            90,
        )



class PrematchGuardTests(unittest.TestCase):
    def test_status_and_kickoff_must_agree(self):
        now=datetime.now(timezone.utc)
        self.assertFalse(_is_prematch_candidate("scheduled", {}, now))
        self.assertFalse(_is_prematch_candidate("scheduled", {"kickoff_datetime_utc":now.isoformat()}, now))
        self.assertFalse(_is_prematch_candidate("live", {"kickoff_datetime_utc":(now+timedelta(hours=1)).isoformat()}, now))
        self.assertTrue(_is_prematch_candidate("scheduled", {"kickoff_datetime_utc":(now+timedelta(hours=1)).isoformat()}, now))

    def test_live_score_requires_same_clock_and_nonnegative_integer_scores(self):
        self.assertEqual(_observed_live_score({"data":{"minute":80,"score_home":1,"score_away":0}}, {}, 80, 0), {"home":1,"away":0})
        self.assertIsNone(_observed_live_score({"data":{"minute":79,"score_home":1,"score_away":0}}, {}, 80, 0))
        self.assertIsNone(_observed_live_score({"data":{"minute":80,"score_home":1}}, {"score_home":1,"score_away":0}, 80, 0))


class BttsScanRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_upcoming_match_builds_btts_inputs_with_league_average(self):
        from unittest.mock import AsyncMock, patch
        from app.scan_service import run_global_scan

        home = {
            "matches": 10,
            "home": {"matches": 5, "goals_scored_per_match": 1.8, "goals_conceded_per_match": 1.0},
        }
        away = {
            "matches": 10,
            "away": {"matches": 5, "goals_scored_per_match": 1.4, "goals_conceded_per_match": 1.2},
        }
        cache = {
            "available": True,
            "generated_at": "2026-12-16T00:00:00Z",
            "leagues": {
                "league-1": {
                    # Explicit provider-like metadata: this fixture is a
                    # domestic league, not an ambiguous competition.
                    "country": "England",
                    "competition_type": "league",
                    "season": "2026/2027",
                    "league_average_goals_per_team_match": 1.35,
                    "teams": {"home-1": home, "away-1": away},
                    "events_complete": False,
                    "event_coverage_percent": 0,
                }
            },
        }
        fixture = {
            "id": "fixture-1",
            "status": "scheduled",
            "time_utc": (datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
            "league": {"id": "league-1", "name": "Test League"},
            "home_team": {"id": "home-1", "name": "Home"},
            "away_team": {"id": "away-1", "name": "Away"},
        }

        with patch("app.scan_service.load_history_cache", return_value=cache), \
             patch("app.scan_service.get_pitchapi_date", new=AsyncMock(return_value={})), \
             patch("app.scan_service.extract_matches", return_value=[fixture]), \
             patch("app.scan_service.btts_probability", return_value=80.0) as probability:
            result = await run_global_scan()

        self.assertEqual(result["selections_count"], 1)
        self.assertEqual(result["active_scanners"], ["BTTS"])
        self.assertEqual(set(result["paused_scanners"]), {"First Half Goal","Late Goal","Late Goal Timing"})
        for name in result["paused_scanners"]:
            self.assertEqual(result["scanner_summary"][name]["state"],"paused")
            self.assertEqual(result["scanner_summary"][name]["evaluated"],0)
        self.assertEqual(result["selections"][0]["scanners"]["BTTS"]["score"], 80.0)
        self.assertEqual(result["selections"][0]["research_identity"], {
            "league_id": "league-1", "season": "2026/2027",
            "home_team_id": "home-1", "away_team_id": "away-1",
        })
        self.assertEqual(
            result["selections"][0]["model_inputs"],
            {
                "home_scored_per_match": 1.8,
                "home_conceded_per_match": 1.0,
                "away_scored_per_match": 1.4,
                "away_conceded_per_match": 1.2,
                "league_average_goals_per_team_match": 1.35,
            },
        )
        self.assertEqual(
            result["selections"][0]["scanners"]["BTTS"]["model_version"],
            "btts-poisson-venue-v1",
        )
        self.assertEqual(
            result["selections"][0]["scanner_inputs"]["BTTS"],
            {
                "attack_home": 1.8,
                "defence_home": 1.0,
                "attack_away": 1.4,
                "defence_away": 1.2,
                "league_average": 1.35,
            },
        )
        probability.assert_called_once_with(
            attack_home=1.8,
            defence_home=1.0,
            attack_away=1.4,
            defence_away=1.2,
            league_average=1.35,
        )


if __name__ == "__main__":
    unittest.main()

