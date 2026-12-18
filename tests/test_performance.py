import unittest

from datetime import datetime, timezone

from scripts.update_performance import (
    _append_new_selections, _append_new_evaluations, _append_new_model_snapshots,
    _model_snapshot_summary, _evaluation_summary, _should_check_pending, _summary,
    _reconcile_legacy_selected_evaluations,
    _league_summary, _seed_legacy_audit, outcome, score_pair,
)


class PerformanceSettlementTests(unittest.TestCase):

    def test_existing_ledger_rows_are_imported_once_into_audit_trail(self):
        audit = []
        rows = [{"match_id": "old-1", "scanner": "BTTS", "score": 77,
                 "unit": "percent", "status": "pending", "selected_at": "2026-12-01"}]
        _seed_legacy_audit(rows, audit)
        _seed_legacy_audit(rows, audit)
        self.assertEqual(len(audit), 1)
        self.assertEqual(audit[0]["event"], "legacy_selection_imported")

    def test_selection_is_recorded_in_append_only_audit_log(self):
        records, audit = [], []
        scan = {"generated_at": "2026-12-16T20:00:00+00:00", "selections": [{
            "match_id": "m-audit", "league": "Test League",
            "scanners": {"BTTS": {"selected": True, "score": 81, "unit": "percent"}}
        }]}
        _append_new_selections(scan, records, audit)
        _append_new_selections(scan, records, audit)
        self.assertEqual(len(records), 1)
        self.assertEqual(len(audit), 1)
        self.assertEqual(audit[0]["event"], "selection_recorded")


    def test_selection_persists_model_version_and_quality_snapshot(self):
        records, audit = [], []
        scan = {"generated_at": "2026-12-17T10:00:00+00:00", "selections": [{
            "match_id": "m-snapshot", "league": "Test League",
            "home_team": "Home", "away_team": "Away",
            "history_sample": {"event_history_complete": True, "event_coverage_percent": 100.0},
            "data_quality": {"score": 100, "flags": []},
            "scanner_inputs": {"BTTS": {"attack_home": 1.4, "defence_away": 1.1}},
            "scanners": {"BTTS": {
                "selected": True, "score": 81, "unit": "percent",
                "model_version": "btts-poisson-venue-v1",
                "method": "Poisson venue split",
            }},
        }]}
        _append_new_selections(scan, records, audit)
        row = records[0]
        self.assertEqual(row["model_version"], "btts-poisson-venue-v1")
        self.assertEqual(row["model_snapshot"]["inputs"]["attack_home"], 1.4)
        self.assertEqual(row["model_snapshot"]["data_quality"]["score"], 100)
        self.assertEqual(row["model_snapshot"]["history_sample"]["event_coverage_percent"], 100.0)
        self.assertEqual(audit[0]["model_version"], "btts-poisson-venue-v1")
        self.assertEqual(audit[0]["data_quality_score"], 100)

    def test_selected_and_below_threshold_evaluations_are_persisted_once(self):
        rows, audit = [], []
        scan = {
            "generated_at": "2026-12-17T10:00:00+00:00",
            "all_matches": [{
                "match_id": "m-eval",
                "league": "Test League",
                "home_team": "Home",
                "away_team": "Away",
                "kickoff_datetime_utc": "2026-12-18T18:00:00Z",
                "history_sample": {"event_history_complete": True, "event_coverage_percent": 100.0},
                "data_quality": {"score": 100, "flags": []},
                "scanner_inputs": {
                    "BTTS": {"attack_home": 1.4, "defence_away": 1.1},
                    "First Half Goal": {"home": {"first_half_scored": 70}, "away": {"first_half_scored": 60}},
                },
                "scanners": {
                    "BTTS": {"selected": True, "score": 81, "unit": "percent",
                             "model_version": "btts-poisson-venue-v1", "method": "Poisson venue split"},
                    "First Half Goal": {"selected": False, "score": 62, "unit": "points_out_of_100",
                                        "model_version": "first-half-weighted-v1", "breakdown": {"frequency": 20}},
                },
            }],
        }
        _append_new_evaluations(scan, rows, audit)
        _append_new_evaluations(scan, rows, audit)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(audit), 2)
        self.assertEqual({row["selected"] for row in rows}, {True, False})
        self.assertEqual({row["status"] for row in rows}, {"pending"})
        by_scanner = {row["scanner"]: row for row in rows}
        self.assertEqual(by_scanner["BTTS"]["model_version"], "btts-poisson-venue-v1")
        self.assertEqual(by_scanner["BTTS"]["model_snapshot"]["inputs"]["attack_home"], 1.4)
        self.assertEqual(by_scanner["First Half Goal"]["model_version"], "first-half-weighted-v1")
        self.assertEqual(by_scanner["First Half Goal"]["model_snapshot"]["breakdown"]["frequency"], 20)
        self.assertEqual(by_scanner["First Half Goal"]["model_snapshot"]["data_quality"]["score"], 100)

    def test_model_snapshots_are_append_only_and_capture_rejected_markets(self):
        snapshots, audit = [], []
        scan = {
            "generated_at": "2026-12-17T12:00:00+00:00",
            "all_matches": [{
                "match_id": "m-snapshots",
                "history_sample": {"event_history_complete": True, "event_coverage_percent": 100.0},
                "data_quality": {"score": 100, "flags": []},
                "scanner_inputs": {
                    "BTTS": {"attack_home": 1.4},
                    "First Half Goal": {"home": {"first_half_scored": 70}},
                },
                "scanners": {
                    "BTTS": {"selected": True, "score": 81, "unit": "percent",
                             "model_version": "btts-poisson-venue-v1"},
                    "First Half Goal": {"selected": False, "score": 62, "unit": "points_out_of_100",
                                        "model_version": "first-half-weighted-v1"},
                },
            }],
        }
        _append_new_model_snapshots(scan, snapshots, audit)
        _append_new_model_snapshots(scan, snapshots, audit)
        self.assertEqual(len(snapshots), 2)
        self.assertEqual(len(audit), 2)
        btts = next(row for row in snapshots if row["scanner"] == "BTTS")
        self.assertEqual(btts["model_snapshot"]["inputs"]["attack_home"], 1.4)
        self.assertEqual(btts["model_snapshot"]["data_quality"]["score"], 100)
        self.assertEqual(btts["selected"], True)
        summary = _model_snapshot_summary(snapshots)
        self.assertEqual(summary["BTTS"]["btts-poisson-venue-v1"]["snapshots"], 1)
        self.assertEqual(summary["First Half Goal"]["first-half-weighted-v1"]["below_threshold"], 1)

    def test_model_snapshot_identity_keeps_versions_and_live_minutes_distinct(self):
        snapshots = []
        scan = {"generated_at": "2026-12-17T12:00:00+00:00", "all_matches": [{
            "match_id": "m-live",
            "scanners": {
                "Late Goal": {"model_version": "late-goal-live-v1", "prediction_type": "live_75_plus",
                              "minute": 82, "score": 80, "selected": True},
                "Late Goal Timing": {"model_version": "late-goal-timing-experimental-v1",
                                     "prediction_type": "live_timing", "minute": 82, "score": 77,
                                     "selected": True},
            },
        }]}
        _append_new_model_snapshots(scan, snapshots)
        _append_new_model_snapshots(scan, snapshots)
        scan["generated_at"] = "2026-12-17T12:30:00+00:00"
        scan["all_matches"][0]["scanners"]["Late Goal"]["minute"] = 86
        _append_new_model_snapshots(scan, snapshots)
        self.assertEqual(len(snapshots), 3)
        self.assertEqual({row["minute"] for row in snapshots if row["scanner"] == "Late Goal"}, {82, 86})

    def test_legacy_selected_picks_are_backfilled_once_with_verified_outcomes(self):
        selections = [
            {"match_id": "old-win", "scanner": "BTTS", "selected": True,
             "score": 81, "unit": "percent", "status": "won",
             "selected_at": "2026-12-01T10:00:00+00:00",
             "final_score": {"home": 2, "away": 1}},
            {"match_id": "old-pending", "scanner": "BTTS", "selected": True,
             "score": 77, "status": "pending", "selected_at": "2026-12-02T10:00:00+00:00"},
            {"match_id": "not-selected", "scanner": "BTTS", "selected": False,
             "score": 60, "status": "won"},
        ]
        evaluations, audit = [], []
        self.assertEqual(_reconcile_legacy_selected_evaluations(selections, evaluations, audit), 2)
        self.assertEqual(_reconcile_legacy_selected_evaluations(selections, evaluations, audit), 0)
        self.assertEqual(len(evaluations), 2)
        won = next(row for row in evaluations if row["match_id"] == "old-win")
        pending = next(row for row in evaluations if row["match_id"] == "old-pending")
        self.assertEqual((won["status"], won["market_outcome"]), ("settled", "won"))
        self.assertEqual(won["evaluation_source"], "legacy_selection_backfill")
        self.assertEqual(won["final_score"], {"home": 2, "away": 1})
        self.assertEqual((pending["status"], pending["market_outcome"]), ("pending", None))
        self.assertEqual(len(audit), 2)

    def test_existing_selected_evaluation_is_not_duplicated_by_legacy_backfill(self):
        selections = [{"match_id": "same", "scanner": "BTTS", "selected": True,
                       "status": "won", "score": 80}]
        evaluations = [{"match_id": "same", "scanner": "BTTS", "selected": True,
                        "status": "settled", "market_outcome": "lost"}]
        self.assertEqual(_reconcile_legacy_selected_evaluations(selections, evaluations), 0)
        self.assertEqual(len(evaluations), 1)
        self.assertEqual(evaluations[0]["market_outcome"], "lost")

    def test_evaluation_summary_separates_selected_from_rejected_outcomes(self):
        summary = _evaluation_summary([
            {"scanner": "BTTS", "selected": True, "status": "settled", "market_outcome": "won"},
            {"scanner": "BTTS", "selected": True, "status": "settled", "market_outcome": "lost"},
            {"scanner": "BTTS", "selected": False, "status": "settled", "market_outcome": "won"},
            {"scanner": "BTTS", "selected": False, "status": "pending", "market_outcome": None},
        ])["BTTS"]
        self.assertEqual(summary["evaluated"], 4)
        self.assertEqual(summary["selected"], 2)
        self.assertEqual(summary["below_threshold"], 2)
        self.assertEqual(summary["selected_outcomes"]["success_rate"], 50.0)
        self.assertEqual(summary["below_threshold_outcomes"]["success_rate"], 100.0)
        self.assertEqual(summary["below_threshold_outcomes"]["pending"], 1)

    def test_evaluation_outcome_uses_the_same_market_definition_for_rejected_pick(self):
        result = outcome(
            {"scanner": "BTTS", "selected": False},
            {"status": "finished", "score_home": 2, "score_away": 1},
            None,
        )
        self.assertEqual(result["status"], "won")

    def test_league_summary_is_split_by_market_and_uses_settled_picks(self):
        summary = _league_summary([
            {"league": "League A", "scanner": "BTTS", "status": "won"},
            {"league": "League A", "scanner": "BTTS", "status": "lost"},
            {"league": "League A", "scanner": "Late Goal", "status": "pending"},
        ])
        self.assertEqual(summary["League A"]["BTTS"]["success_rate"], 50.0)
        self.assertNotIn("Late Goal", summary["League A"])

    def test_pitchapi_top_level_score_fields_are_read(self):
        self.assertEqual(score_pair({
            "status": "finished",
            "score_home": 2,
            "score_away": 1,
        }), (2, 1))

    def test_nested_score_fields_are_read(self):
        self.assertEqual(score_pair({
            "status": "finished",
            "score": {"home": 0, "away": 0},
        }), (0, 0))

    def test_btts_uses_final_score(self):
        result = outcome(
            {"scanner": "BTTS"},
            {"data": {"status": "finished", "score_home": 1, "score_away": 2}},
            None,
        )
        self.assertEqual(result["status"], "won")

    def test_btts_zero_in_final_score_is_a_loss(self):
        result = outcome(
            {"scanner": "BTTS"},
            {"status": "finished", "score_home": 0, "score_away": 2},
            None,
        )
        self.assertEqual(result["status"], "lost")

    def test_first_half_includes_stoppage_time_at_45(self):
        result = outcome(
            {"scanner": "First Half Goal"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            {"data": {"events": [{"event_type": "goal", "minute": "45+2"}]}},
        )
        self.assertEqual(result["status"], "won")

    def test_late_goal_prematch_includes_minute_75(self):
        result = outcome(
            {"scanner": "Late Goal", "prediction_type": "pre_match"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            [{"event_type": "goal", "minute": 75}],
        )
        self.assertEqual(result["status"], "won")

    def test_live_late_goal_requires_goal_after_selection_minute(self):
        entry = {"scanner": "Late Goal", "prediction_type": "live_75_plus", "minute": 85}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        same_minute = outcome(entry, match, [{"event_type": "goal", "minute": 85}])
        after_minute = outcome(entry, match, [{"event_type": "goal", "minute": 86}])
        self.assertEqual(same_minute["status"], "lost")
        self.assertEqual(after_minute["status"], "won")

    def test_live_late_goal_in_stoppage_time_after_90_is_counted(self):
        entry = {"scanner": "Late Goal", "prediction_type": "live_75_plus", "minute": 90}
        match = {"status": "finished", "score_home": 1, "score_away": 0}
        result = outcome(
            entry,
            match,
            [{"event_type": "goal", "minute": 90, "minute_added": 2}],
        )
        self.assertEqual(result["status"], "won")
        self.assertEqual(result["goal_times"], [{"minute": 90, "minute_added": 2}])


    def test_event_market_settles_after_safe_duplicate_goal_reconciliation(self):
        match = {
            "data": {
                "status": "finished",
                "score_home": 4,
                "score_away": 3,
                "home_team": {"id": "home"},
                "away_team": {"id": "away"},
            }
        }
        events = {"data": {"events": [
            {"event_type": "goal", "minute": 6, "team_id": "away", "score_home": 0, "score_away": 0},
            {"event_type": "goal", "minute": 24, "team_id": "away", "score_home": 0, "score_away": 1},
            {"event_type": "goal", "minute": 34, "team_id": "away", "score_home": 0, "score_away": 2},
            {"event_type": "goal", "minute": 46, "team_id": "home", "score_home": 0, "score_away": 3},
            {"event_type": "goal", "minute": 47, "team_id": "home", "score_home": 0, "score_away": 3},
            {"event_type": "goal", "minute": 54, "team_id": "home", "score_home": 1, "score_away": 3},
            {"event_type": "goal", "minute": 77, "team_id": "home", "score_home": 2, "score_away": 3},
            {"event_type": "goal", "minute": 87, "team_id": "home", "score_home": 3, "score_away": 3},
            {"event_type": "goal", "minute": 88, "team_id": "home", "score_home": 3, "score_away": 3},
        ]}}
        result = outcome({"scanner": "First Half Goal"}, match, events)
        self.assertIsNotNone(result)
        self.assertEqual(result["status"], "won")
        self.assertEqual(len(result["goal_times"]), 7)

    def test_inconsistent_event_count_stays_unsettled(self):
        result = outcome(
            {"scanner": "Late Goal", "prediction_type": "pre_match"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            [{"event_type": "goal", "minute": 20},
             {"event_type": "goal", "minute": 82}],
        )
        self.assertIsNone(result)

    def test_missing_event_list_stays_unsettled(self):
        result = outcome(
            {"scanner": "Late Goal", "prediction_type": "pre_match"},
            {"status": "finished", "score_home": 1, "score_away": 0},
            {"data": {"events_unavailable": True}},
        )
        self.assertIsNone(result)


    def test_pre_match_and_live_late_goal_are_distinct_entries(self):
        records = []
        pre_match = {"match_id": "m1", "scanners": {"Late Goal": {
            "selected": True, "score": 81, "prediction_type": "pre_match"
        }}}
        live = {"match_id": "m1", "scanners": {"Late Goal": {
            "selected": True, "score": 84, "prediction_type": "live_75_plus", "minute": 82
        }}}
        _append_new_selections({"selections": [pre_match]}, records)
        _append_new_selections({"selections": [live]}, records)
        self.assertEqual(len(records), 2)
        self.assertEqual({row["prediction_type"] for row in records}, {"pre_match", "live_75_plus"})

    def test_same_live_minute_is_deduplicated_but_new_minute_is_recorded(self):
        records = []
        first = {"match_id": "m2", "scanners": {"Late Goal": {
            "selected": True, "score": 80, "prediction_type": "live_75_plus", "minute": 82
        }}}
        later = {"match_id": "m2", "scanners": {"Late Goal": {
            "selected": True, "score": 83, "prediction_type": "live_75_plus", "minute": 86
        }}}
        _append_new_selections({"selections": [first]}, records)
        _append_new_selections({"selections": [first]}, records)
        _append_new_selections({"selections": [later]}, records)
        self.assertEqual(len(records), 2)
        self.assertEqual({row["minute"] for row in records}, {82, 86})

    def test_roi_status_distinguishes_no_decided_picks(self):
        summary = _summary([])["BTTS"]
        self.assertIsNone(summary["roi_percent"])
        self.assertEqual(summary["roi_status"], "no_decided_picks")

    def test_missing_match_id_is_not_added_to_ledger(self):
        records = []
        _append_new_selections({
            "selections": [{
                "scanners": {"BTTS": {"selected": True, "score": 80}}
            }]
        }, records)
        self.assertEqual(records, [])

    def test_future_fixture_is_not_polled(self):
        entry = {"kickoff_datetime_utc": "2026-12-17T20:00:00+00:00"}
        now = datetime(2026, 12, 17, 18, 0, tzinfo=timezone.utc)
        self.assertFalse(_should_check_pending(entry, now))

    def test_roi_requires_odds_for_every_decided_pick(self):
        records = [
            {"scanner": "BTTS", "status": "won", "decimal_odds": 2.0},
            {"scanner": "BTTS", "status": "lost", "decimal_odds": None},
        ]
        summary = _summary(records)["BTTS"]
        self.assertIsNone(summary["roi_percent"])
        self.assertEqual(summary["roi_status"], "missing_odds")
        self.assertEqual(summary["success_rate"], 50.0)

    def test_unfinished_match_stays_pending(self):
        result = outcome(
            {"scanner": "BTTS"},
            {"status": "in_progress", "score_home": 1, "score_away": 1},
            None,
        )
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
