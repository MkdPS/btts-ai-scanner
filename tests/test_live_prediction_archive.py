import json
import tempfile
import unittest
from pathlib import Path

from scripts.update_live_predictions import build_snapshots, update_ledger


def scan_with(*predictions):
    matches = []
    for index, prediction in enumerate(predictions):
        matches.append({
            "match_id": f"match-{index}",
            "date": "2026-12-18",
            "league": "Test League",
            "home_team": "Home",
            "away_team": "Away",
            "status": "second_half",
            "data_quality": {"score": 90},
            "scanner_inputs": {"Late Goal": {"home": {"late_scored": 80}}},
            "scanners": {"Late Goal": prediction},
        })
    return {"status": "ok", "generated_at": "2026-12-18T10:00:00+00:00", "all_matches": matches}


def prediction(score, selected):
    return {
        "score": score,
        "selected": selected,
        "threshold": 75,
        "unit": "points_out_of_100",
        "prediction_type": "live_75_plus",
        "model_version": "late-goal-live-v1",
        "minute": 82,
        "breakdown": {"frequency": 24},
    }


class LivePredictionArchiveTests(unittest.TestCase):
    def test_archives_selected_and_rejected_live_predictions(self):
        rows = build_snapshots(scan_with(prediction(81.5, True), prediction(68.0, False)))
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["selected"])
        self.assertFalse(rows[1]["selected"])
        self.assertIsNone(rows[0]["outcome"])
        self.assertFalse(rows[0]["outcome_verified"])

    def test_rejects_non_live_or_invalid_score_records(self):
        invalid = prediction(90, True)
        invalid["prediction_type"] = "prematch"
        with self.assertRaises(ValueError):
            build_snapshots(scan_with(invalid))
        invalid_score = prediction(101, True)
        with self.assertRaises(ValueError):
            build_snapshots(scan_with(invalid_score))

    def test_archive_update_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            scan_path = Path(tmp) / "scan.json"
            ledger_path = Path(tmp) / "live_goal_predictions.json"
            scan_path.write_text(json.dumps(scan_with(prediction(79, True))), encoding="utf-8")
            first = update_ledger(scan_path, ledger_path)
            second = update_ledger(scan_path, ledger_path)
            self.assertEqual(first["snapshots_added"], 1)
            self.assertEqual(second["snapshots_added"], 0)
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
            self.assertEqual(ledger["snapshots_count"], 1)
            self.assertEqual(ledger["selected_snapshots_count"], 1)

    def test_requires_successful_scan_and_all_matches(self):
        with self.assertRaises(ValueError):
            build_snapshots({"status": "history_missing", "generated_at": "x", "all_matches": []})
        with self.assertRaises(ValueError):
            build_snapshots({"status": "ok", "generated_at": "x"})


if __name__ == "__main__":
    unittest.main()
