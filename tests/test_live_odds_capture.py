import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import capture_live_odds


class LiveOddsProviderFailureTests(unittest.TestCase):
    def test_suspended_provider_is_recorded_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "performance.json"
            ledger.write_text(json.dumps({
                "version": 1,
                "selections": [],
                "audit_log": [],
                "live_odds_provider": {
                    "name": "API-Football",
                    "status": "active",
                    "last_poll_at": "2026-12-17T10:00:00+00:00",
                },
            }), encoding="utf-8")
            with patch.object(capture_live_odds, "KEY", "test-key"), patch.object(
                capture_live_odds, "LEDGER", ledger
            ), patch.object(
                capture_live_odds, "get_market_id",
                side_effect=RuntimeError("API-Football error: {'access': 'Your account is suspended'}"),
            ):
                capture_live_odds.main()

            result = json.loads(ledger.read_text(encoding="utf-8"))
            provider = result["live_odds_provider"]
            self.assertEqual(provider["status"], "suspended")
            self.assertEqual(provider["snapshots_added"], 0)
            self.assertIn("suspendu", provider["last_error"].lower())
            self.assertEqual(result["selections"], [])

    def test_non_suspension_provider_error_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "performance.json"
            ledger.write_text(json.dumps({"selections": [], "audit_log": []}), encoding="utf-8")
            with patch.object(capture_live_odds, "KEY", "test-key"), patch.object(
                capture_live_odds, "LEDGER", ledger
            ), patch.object(
                capture_live_odds, "get_market_id",
                side_effect=RuntimeError("temporary provider outage"),
            ):
                capture_live_odds.main()

            result = json.loads(ledger.read_text(encoding="utf-8"))
            self.assertEqual(result["live_odds_provider"]["status"], "unavailable")
            self.assertEqual(result["live_odds_provider"]["snapshots_added"], 0)


if __name__ == "__main__":
    unittest.main()
