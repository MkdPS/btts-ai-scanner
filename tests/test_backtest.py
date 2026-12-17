import unittest

from scripts.backtest import (
    event_sample_counts, goal_flags, is_domestic_league_match, parse_date,
    raw_components, weighted_score, btts_calibration, strategy_availability,
    model_version_manifest, matches_before_kickoff,
)


class BacktestSafetyTests(unittest.TestCase):
    def test_backtest_model_version_manifest_marks_live_models_unbacktested(self):
        manifest = model_version_manifest()
        self.assertEqual(set(manifest["backtested"]), {"BTTS", "First Half Goal"})
        self.assertEqual(
            set(manifest["live_only_not_backtested"]),
            {"Late Goal", "Late Goal Timing"},
        )
        self.assertEqual(manifest["backtested"]["BTTS"], "btts-poisson-venue-v1")

    def test_backtest_uses_only_domestic_league_metadata(self):
        metadata = {
            "league-1": {"league_name": "Ligue 1", "country": "France"},
            "cup-1": {"league_name": "FA Cup", "country": "England"},
            "int-1": {"league_name": "Champions League", "country": "INT-2"},
        }
        self.assertTrue(is_domestic_league_match({"league_id": "league-1"}, metadata))
        self.assertFalse(is_domestic_league_match({"league_id": "cup-1"}, metadata))
        self.assertFalse(is_domestic_league_match({"league_id": "int-1"}, metadata))
        self.assertFalse(is_domestic_league_match({"league_id": "missing"}, metadata))


    def test_live_late_goal_is_explicitly_not_evaluated_by_prematch_backtest(self):
        status = strategy_availability()["Late Goal"]
        self.assertEqual(status["status"], "not_evaluable_without_live_snapshots")
        self.assertEqual(status["prediction_type"], "live_75_plus")
        self.assertIn("timestamped live prediction snapshots", status["reason"])

    def test_goal_flags_include_first_half_and_late_periods(self):
        flags = goal_flags([
            {"event_type": "goal", "minute": 45, "minute_added": 2},
            {"event_type": "goal", "minute": 88, "minute_added": 0},
        ])
        self.assertEqual(flags, {"first_half": True, "late_goal": True})

    def test_goal_flags_parse_stoppage_time_strings(self):
        self.assertEqual(
            goal_flags([{"event_type": "goal", "minute": "45+3"}]),
            {"first_half": True, "late_goal": False},
        )

    def test_empty_event_list_is_valid_no_goal_history(self):
        self.assertEqual(goal_flags([]), {"first_half": False, "late_goal": False})

    def test_missing_event_list_is_not_treated_as_no_goals(self):
        self.assertIsNone(goal_flags(None))

    def test_goal_flags_reject_event_count_that_disagrees_with_final_score(self):
        self.assertIsNone(goal_flags([
            {"event_type": "goal", "minute": 20},
            {"event_type": "goal", "minute": 80},
        ], 1, 0))

    def test_goal_flags_accepts_uppercase_provider_goal_type(self):
        self.assertEqual(
            goal_flags([{"event_type": "Goal", "minute": 80}], 0, 1),
            {"first_half": False, "late_goal": True},
        )

    def test_date_parser_handles_utc_and_rejects_bad_values(self):
        self.assertIsNotNone(parse_date("2026-12-16T18:00:00Z"))
        self.assertIsNone(parse_date("unknown"))


    def test_walk_forward_excludes_same_time_and_future_matches(self):
        kickoff = parse_date("2026-12-17T18:00:00Z")
        prior = [
            {"match_id": "earlier", "date": "2026-12-17T17:59:00Z"},
            {"match_id": "same_time", "date": "2026-12-17T18:00:00Z"},
            {"match_id": "later", "date": "2026-12-17T18:01:00Z"},
            {"match_id": "invalid_date", "date": "unknown"},
        ]
        eligible = matches_before_kickoff(prior, kickoff)
        self.assertEqual([row["match_id"] for row in eligible], ["earlier"])

    def test_weight_profiles_use_normalized_component_inputs(self):
        pair = (
            {
                "first_half_scored": 100, "first_half_conceded": 100,
                "home_away_scored": 100, "home_away_conceded": 100,
                "last5_form": 100, "attack_defense": 100,
            },
            {
                "first_half_scored": 100, "first_half_conceded": 100,
                "home_away_scored": 100, "home_away_conceded": 100,
                "last5_form": 100, "attack_defense": 100,
            },
        )
        components = raw_components(pair, True)
        weights = {
            "frequency": 0.30, "conceded": 0.25, "home_away": 0.20,
            "form": 0.15, "dynamics": 0.10,
        }
        self.assertEqual(weighted_score(components, weights), 100.0)

    def test_btts_brier_score_is_zero_for_perfect_extreme_predictions(self):
        result = btts_calibration([
            {"score": 100.0, "won": True},
            {"score": 0.0, "won": False},
        ])
        self.assertEqual(result["brier_score"], 0.0)

    def test_btts_calibration_reports_sampled_probability_bins(self):
        result = btts_calibration([
            {"score": 80.0, "won": True},
            {"score": 82.0, "won": False},
        ])
        self.assertEqual(result["bins"][0]["sample"], 2)
        self.assertEqual(result["bins"][0]["observed_percent"], 50.0)

    def test_event_samples_count_home_and_away_venues(self):
        matches = [
            {"match_id": "1", "home_team_id": "A", "away_team_id": "B", "score_home": 0, "score_away": 0},
            {"match_id": "2", "home_team_id": "C", "away_team_id": "A", "score_home": 0, "score_away": 0},
        ]
        total, home, away = event_sample_counts(matches, {"1": [], "2": []}, "A")
        self.assertEqual((total, home, away), (2, 1, 1))


if __name__ == "__main__":
    unittest.main()
