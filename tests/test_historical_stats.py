import unittest

from app.data_normalizer import normalize_stats, normalize_advanced, normalize_events
from app.historical_stats import build_team_history, btts_inputs, first_half_inputs, late_goal_inputs, reconcile_goal_events



class BttsSampleQualityTests(unittest.TestCase):
    def _team(self, matches=10, venue_matches=6):
        return {
            "matches": matches,
            "home": {
                "matches": venue_matches,
                "goals_scored_per_match": 1.8,
                "goals_conceded_per_match": 1.2,
            },
            "away": {
                "matches": venue_matches,
                "goals_scored_per_match": 1.4,
                "goals_conceded_per_match": 1.5,
            },
        }

    def test_btts_accepts_adequate_season_and_venue_samples(self):
        result = btts_inputs(self._team(), self._team(), 1.35)
        self.assertIsNotNone(result)

    def test_btts_rejects_small_overall_season_sample(self):
        self.assertIsNone(btts_inputs(self._team(matches=7), self._team(), 1.35))

    def test_btts_rejects_small_home_or_away_venue_sample(self):
        self.assertIsNone(btts_inputs(self._team(venue_matches=4), self._team(), 1.35))

    def test_btts_rejects_missing_league_average(self):
        self.assertIsNone(btts_inputs(self._team(), self._team(), None))


class NormalizerTests(unittest.TestCase):
    def test_stats_accepts_period_dictionary_and_excludes_xg(self):
        payload = {"data": {"periods": {
            "All": {"groups": [{"group_name": "Shots", "items": [
                {"key": "shots", "title": "Shots", "home": "10", "away": "8"},
                {"key": "xg", "title": "Expected Goals", "home": "1.2", "away": "0.8"},
            ]}]},
            "FirstHalf": {"groups": []},
        }}}
        result = normalize_stats(payload)
        self.assertIn("All", result["periods"])
        self.assertIn("shots", result["periods"]["All"]["Shots"])
        self.assertNotIn("xg", result["periods"]["All"]["Shots"])
        self.assertFalse(result["xg_used"])

    def test_advanced_whitelist_drops_xg_metrics(self):
        result = normalize_advanced({"data": {"teams": [
            {"team_id": "t_home", "side": "home", "actions": 12,
             "territory": {"box_entries": 5, "xg": 1.7}}
        ]}})
        self.assertEqual(result["teams"][0]["team"]["id"], "t_home")
        self.assertIn("box_entries", result["teams"][0]["metrics"])
        self.assertNotIn("xg", result["teams"][0]["metrics"])


    def test_malformed_event_payload_is_unavailable_not_zero_goals(self):
        matches = [{
            "id": "m1", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 1, "score_away": 0,
        }]
        result = build_team_history(matches, {"m1": {}})
        self.assertIsNone(result["teams"]["home"]["late_goal"]["scored_rate"])
        self.assertEqual(result["data_quality"]["matches_with_event_data"], 0)

    def test_exact_goal_count_with_wrong_team_split_is_excluded(self):
        matches = [{
            "id": "wrong-team-split", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 1, "score_away": 0,
        }]
        events = {"wrong-team-split": [{
            "event_type": "goal", "minute": 82, "team_id": "away",
        }]}
        result = build_team_history(matches, events)
        self.assertEqual(result["data_quality"]["matches_with_invalid_event_data"], 1)
        self.assertIsNone(result["teams"]["home"]["late_goal"]["scored_rate"])
        self.assertIsNone(result["teams"]["away"]["late_goal"]["scored_rate"])

    def test_event_history_with_goal_count_mismatch_is_excluded(self):
        matches = [{
            "id": "bad-events", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 1, "score_away": 0,
        }]
        events = {"bad-events": [
            {"event_type": "goal", "minute": 20, "team_id": "home"},
            {"event_type": "goal", "minute": 82, "team_id": "home"},
        ]}
        result = build_team_history(matches, events)
        self.assertIsNone(result["teams"]["home"]["late_goal"]["scored_rate"])
        self.assertEqual(result["data_quality"]["matches_with_event_data"], 0)
        self.assertEqual(result["data_quality"]["matches_with_invalid_event_data"], 1)
        self.assertFalse(result["teams"]["home"]["recent_matches"][0]["event_available"])

    def test_stoppage_time_goals_stay_in_their_correct_periods(self):
        matches = [{
            "id": "stoppage-time", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 1, "score_away": 1,
        }]
        events = {"stoppage-time": [
            {"event_type": "goal", "minute": "45+2", "team_id": "home"},
            {"event_type": "goal", "minute": "90+4", "team_id": "away"},
        ]}
        result = build_team_history(matches, events)
        home, away = result["teams"]["home"], result["teams"]["away"]
        self.assertEqual(home["first_half"]["scored_rate"], 100.0)
        self.assertEqual(home["late_goal"]["scored_rate"], 0.0)
        self.assertEqual(away["late_goal"]["scored_rate"], 100.0)

    def test_explicitly_disallowed_goal_is_not_counted_as_a_scoring_event(self):
        matches = [{
            "id": "var-overturn", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 1, "score_away": 0,
        }]
        events = {"var-overturn": [
            {"event_type": "goal", "minute": 12, "team_id": "home", "is_disallowed": True},
            {"event_type": "goal", "minute": 82, "team_id": "home"},
        ]}
        result = build_team_history(matches, events)
        home = result["teams"]["home"]
        self.assertEqual(result["data_quality"]["matches_with_event_data"], 1)
        self.assertEqual(home["first_half"]["scored_rate"], 0.0)
        self.assertEqual(home["late_goal"]["scored_rate"], 100.0)

    def test_missing_goal_minute_is_excluded_from_period_rates_not_counted_as_no_goal(self):
        matches = [{
            "id": "unknown-minute", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 1, "score_away": 0,
        }]
        events = {"unknown-minute": [{
            "event_type": "goal", "team_id": "home",
        }]}
        result = build_team_history(matches, events)
        home = result["teams"]["home"]
        self.assertEqual(result["data_quality"]["matches_with_event_data"], 1)
        self.assertEqual(result["data_quality"]["matches_with_unusable_timing_data"], 1)
        self.assertEqual(result["data_quality"]["matches_with_timing_data"], 0)
        self.assertIsNone(home["first_half"]["scored_rate"])
        self.assertIsNone(home["late_goal"]["scored_rate"])
        self.assertFalse(home["recent_matches"][0]["event_available"])
        self.assertIsNone(home["recent_matches"][0]["first_half_involvement"])
        self.assertIsNone(home["recent_matches"][0]["late_goal_involvement"])

    def test_zero_zero_match_with_valid_empty_event_list_is_verified(self):
        matches = [{
            "id": "no-goals", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 0, "score_away": 0,
        }]
        result = build_team_history(matches, {"no-goals": []})
        self.assertEqual(result["data_quality"]["matches_with_event_data"], 1)
        self.assertEqual(result["data_quality"]["matches_with_invalid_event_data"], 0)

    def test_numeric_event_team_ids_match_normalized_team_ids(self):
        matches = [{
            "id": "m1", "date": "2026-01-01",
            "home_team": {"id": 10}, "away_team": {"id": 20},
            "score_home": 1, "score_away": 0,
        }]
        events = {"m1": [{"event_type": "GOAL", "minute": 80, "team_id": 10}]}
        result = build_team_history(matches, events)
        self.assertEqual(result["teams"]["10"]["late_goal"]["scored_rate"], 100.0)
        self.assertEqual(result["teams"]["20"]["late_goal"]["conceded_rate"], 100.0)

    def test_events_and_history(self):
        matches = [
            {"id": "m1", "date": "2026-01-01", "home_team": {"id": "h", "name": "Home"},
             "away_team": {"id": "a", "name": "Away"}, "score_home": 1, "score_away": 1},
            {"id": "m2", "date": "2026-01-08", "home_team": {"id": "a", "name": "Away"},
             "away_team": {"id": "h", "name": "Home"}, "score_home": 0, "score_away": 0},
        ]
        events = {
            "m1": [{"event_type": "goal", "minute": 20, "team_id": "h"},
                   {"event_type": "goal", "minute": 78, "team_id": "a"}],
            "m2": [],
        }
        result = build_team_history(matches, events)
        self.assertEqual(result["teams"]["h"]["matches"], 2)
        self.assertEqual(result["teams"]["h"]["late_goal"]["scored_rate"], 0.0)
        self.assertEqual(result["teams"]["a"]["late_goal"]["scored_rate"], 50.0)
        # Two matches are not a valid five-match form sample; the scanners
        # must refuse to score this partial history.
        self.assertIsNone(first_half_inputs(result["teams"]["h"], result["teams"]["a"]))
        self.assertIsNone(late_goal_inputs(result["teams"]["h"], result["teams"]["a"]))


    def test_home_and_away_goal_averages_follow_fixture_sides(self):
        matches = [
            {
                "id": "h-at-home", "date": "2026-01-01",
                "home_team": {"id": "h"}, "away_team": {"id": "a"},
                "score_home": 2, "score_away": 1,
            },
            {
                "id": "h-away", "date": "2026-01-08",
                "home_team": {"id": "a"}, "away_team": {"id": "h"},
                "score_home": 0, "score_away": 3,
            },
        ]
        result = build_team_history(matches, {})
        home_team = result["teams"]["h"]
        away_team = result["teams"]["a"]

        self.assertEqual(home_team["home"]["matches"], 1)
        self.assertEqual(home_team["home"]["goals_scored_per_match"], 2.0)
        self.assertEqual(home_team["home"]["goals_conceded_per_match"], 1.0)
        self.assertEqual(home_team["away"]["matches"], 1)
        self.assertEqual(home_team["away"]["goals_scored_per_match"], 3.0)
        self.assertEqual(home_team["away"]["goals_conceded_per_match"], 0.0)

        self.assertEqual(away_team["away"]["goals_scored_per_match"], 1.0)
        self.assertEqual(away_team["away"]["goals_conceded_per_match"], 2.0)
        self.assertEqual(away_team["home"]["goals_scored_per_match"], 0.0)
        self.assertEqual(away_team["home"]["goals_conceded_per_match"], 3.0)

    def test_explicitly_unfinished_scored_fixtures_are_excluded(self):
        matches = [
            {"id": "played", "status": "played", "date": "2026-01-01",
             "home_team": {"id": "h"}, "away_team": {"id": "a"},
             "score_home": 2, "score_away": 1},
            {"id": "live", "status": "in_progress", "date": "2026-01-02",
             "home_team": {"id": "h"}, "away_team": {"id": "b"},
             "score_home": 1, "score_away": 0},
            {"id": "scheduled", "status": "scheduled", "date": "2026-01-03",
             "home_team": {"id": "h"}, "away_team": {"id": "c"},
             "score_home": 0, "score_away": 0},
        ]
        result = build_team_history(matches, {"played": [], "live": [], "scheduled": []})
        self.assertEqual(result["matches_processed"], 1)
        self.assertEqual(result["teams"]["h"]["matches"], 1)
        self.assertNotIn("b", result["teams"])
        self.assertNotIn("c", result["teams"])

    def test_duplicate_fixture_is_counted_once(self):
        match = {
            "id": "duplicate", "status": "finished", "date": "2026-01-01",
            "home_team": {"id": "h"}, "away_team": {"id": "a"},
            "score_home": 2, "score_away": 1,
        }
        result = build_team_history([match, dict(match)], {"duplicate": []})
        self.assertEqual(result["matches_processed"], 1)
        self.assertEqual(result["teams"]["h"]["matches"], 1)



    def test_period_baselines_measure_match_involvement_not_goal_counts(self):
        matches = [
            {"id": "multi", "date": "2026-01-01",
             "home_team": {"id": "h"}, "away_team": {"id": "a"},
             "score_home": 4, "score_away": 0},
            {"id": "none", "date": "2026-01-02",
             "home_team": {"id": "a"}, "away_team": {"id": "h"},
             "score_home": 0, "score_away": 0},
        ]
        events = {
            "multi": [
                {"type": "goal", "minute": 10, "team_id": "h"},
                {"type": "goal", "minute": 20, "team_id": "h"},
                {"type": "goal", "minute": 80, "team_id": "h"},
                {"type": "goal", "minute": 85, "team_id": "h"},
            ],
            "none": [],
        }
        result = build_team_history(matches, events)
        # One of two matches had first-half involvement and one of two had
        # late involvement. Additional goals in those matches do not change
        # the incidence baseline.
        self.assertEqual(result["teams"]["h"]["first_half"]["attack_defense"], 50.0)
        self.assertEqual(result["teams"]["h"]["late_goal"]["attack_defense"], 50.0)



class OwnGoalAttributionTests(unittest.TestCase):
    def _match(self):
        return {
            "id": "own-goal",
            "date": "2026-01-01",
            "status": "played",
            "home_team": {"id": "home"},
            "away_team": {"id": "away"},
            "score_home": 1,
            "score_away": 0,
        }

    def test_team_id_is_credited_side_even_for_own_goal(self):
        events = {
            "own-goal": [{
                "event_type": "Goal",
                "minute": 82,
                "team_id": "home",
                "score_home": 0,
                "score_away": 0,
                "is_own_goal": True,
            }]
        }
        result = build_team_history([self._match()], events)
        self.assertEqual(result["teams"]["home"]["late_goal"]["scored_rate"], 100.0)
        self.assertEqual(result["teams"]["away"]["late_goal"]["conceded_rate"], 100.0)
        self.assertEqual(result["teams"]["away"]["late_goal"]["scored_rate"], 0.0)

    def test_own_goal_without_credited_team_id_is_not_misattributed(self):
        events = {
            "own-goal": [{
                "event_type": "Goal",
                "minute": 82,
                "is_own_goal": True,
            }]
        }
        result = build_team_history([self._match()], events)
        self.assertIsNone(result["teams"]["home"]["late_goal"]["scored_rate"])
        self.assertIsNone(result["teams"]["away"]["late_goal"]["scored_rate"])
        self.assertIsNone(result["teams"]["home"]["first_half"]["scored_rate"])
        self.assertIsNone(result["teams"]["away"]["first_half"]["scored_rate"])
        self.assertTrue(result["teams"]["home"]["recent_matches"][0]["late_goal_involvement"])

    def test_stale_duplicate_goal_rows_reconcile_by_pre_event_score(self):
        events = [
            {"event_type": "goal", "minute": 6, "team_id": "away", "score_home": 0, "score_away": 0},
            {"event_type": "goal", "minute": 24, "team_id": "away", "score_home": 0, "score_away": 1},
            {"event_type": "goal", "minute": 34, "team_id": "away", "score_home": 0, "score_away": 2},
            {"event_type": "goal", "minute": 46, "team_id": "home", "score_home": 0, "score_away": 3},
            {"event_type": "goal", "minute": 47, "team_id": "home", "score_home": 0, "score_away": 3},
            {"event_type": "goal", "minute": 54, "team_id": "home", "score_home": 1, "score_away": 3},
            {"event_type": "goal", "minute": 77, "team_id": "home", "score_home": 2, "score_away": 3},
            {"event_type": "goal", "minute": 87, "team_id": "home", "score_home": 3, "score_away": 3},
            {"event_type": "goal", "minute": 88, "team_id": "home", "score_home": 3, "score_away": 3},
        ]
        reconciled = reconcile_goal_events(events, 4, 3, "home", "away")
        self.assertIsNotNone(reconciled)
        self.assertEqual(len(reconciled), 7)
        match = {
            "id": "duplicate-goal-rows", "date": "2026-01-01",
            "home_team": {"id": "home"}, "away_team": {"id": "away"},
            "score_home": 4, "score_away": 3,
        }
        result = build_team_history([match], {"duplicate-goal-rows": events})
        self.assertEqual(result["data_quality"]["matches_with_event_data"], 1)
        self.assertEqual(result["data_quality"]["matches_with_invalid_event_data"], 0)
        self.assertEqual(result["teams"]["home"]["late_goal"]["scored_rate"], 100.0)
        self.assertEqual(result["teams"]["away"]["late_goal"]["conceded_rate"], 100.0)

    def test_running_score_gap_is_not_repaired_by_guessing(self):
        events = [
            {"event_type": "goal", "minute": 20, "team_id": "away", "score_home": 0, "score_away": 1},
            {"event_type": "goal", "minute": 21, "team_id": "away", "score_home": 0, "score_away": 1},
        ]
        self.assertIsNone(reconcile_goal_events(events, 0, 1, "home", "away"))


class LastFiveEventCoverageTests(unittest.TestCase):
    def _five_match_sample(self):
        matches = []
        events = {}
        for index in range(8):
            home_id, away_id = (("h", "a") if index % 2 == 0 else ("a", "h"))
            match_id = f"m{index}"
            matches.append({
                "id": match_id,
                "date": f"2026-01-{index + 1:02d}",
                "status": "played",
                "home_team": {"id": home_id},
                "away_team": {"id": away_id},
                "score_home": 1,
                "score_away": 1,
            })
            events[match_id] = [
                {"event_type": "goal", "minute": 20, "team_id": home_id},
                {"event_type": "goal", "minute": 80, "team_id": away_id},
            ]
        return matches, events

    def test_last_five_form_requires_all_five_verified_event_lists(self):
        matches, events = self._five_match_sample()
        complete = build_team_history(matches, events)
        self.assertEqual(complete["teams"]["h"]["first_half"]["sample_matches"], 8)
        self.assertEqual(complete["teams"]["h"]["late_goal"]["last5_window_matches"], 5)
        self.assertEqual(complete["teams"]["h"]["home"]["first_half_sample_matches"], 4)
        self.assertEqual(complete["teams"]["a"]["away"]["late_sample_matches"], 4)
        self.assertIsNotNone(first_half_inputs(complete["teams"]["h"], complete["teams"]["a"]))
        self.assertIsNotNone(late_goal_inputs(complete["teams"]["h"], complete["teams"]["a"]))

        incomplete_events = dict(events)
        incomplete_events.pop("m7")
        incomplete = build_team_history(matches, incomplete_events)
        self.assertEqual(incomplete["teams"]["h"]["first_half"]["last5_event_matches"], 4)
        self.assertIsNone(incomplete["teams"]["h"]["first_half"]["last5_form"])
        self.assertIsNone(incomplete["teams"]["h"]["late_goal"]["last5_form"])
        self.assertIsNone(first_half_inputs(incomplete["teams"]["h"], incomplete["teams"]["a"]))
        self.assertIsNone(late_goal_inputs(incomplete["teams"]["h"], incomplete["teams"]["a"]))


if __name__ == "__main__":
    unittest.main()
