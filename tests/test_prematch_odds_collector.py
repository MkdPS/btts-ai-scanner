import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "capture_prematch_odds.py"
spec = importlib.util.spec_from_file_location("capture_prematch_odds", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PrematchOddsCollectorTests(unittest.TestCase):
    def test_normalizes_accents_and_punctuation(self):
        self.assertEqual(module.norm("Waldhof Mannheim"), "waldhofmannheim")
        self.assertEqual(module.norm("Viktoria Köln"), "viktoriakoln")

    def test_matches_exact_pair_and_kickoff(self):
        fixture = {
            "fixture": {"id": 123, "date": "2026-12-19T20:00:00+00:00"},
            "teams": {"home": {"name": "Chelsea"}, "away": {"name": "Aston Villa"}},
        }
        row = {
            "home_team": "Chelsea",
            "away_team": "Aston Villa",
            "kickoff_datetime_utc": "2026-12-19T20:00:00Z",
        }
        chosen, reason = module.choose_fixture([fixture], row)
        self.assertIs(chosen, fixture)
        self.assertEqual(reason, "exact_pair_and_kickoff")

    def test_rejects_team_pair_with_wrong_kickoff(self):
        fixture = {
            "fixture": {"id": 123, "date": "2026-12-19T14:00:00+00:00"},
            "teams": {"home": {"name": "Chelsea"}, "away": {"name": "Aston Villa"}},
        }
        row = {
            "home_team": "Chelsea",
            "away_team": "Aston Villa",
            "kickoff_datetime_utc": "2026-12-19T20:00:00Z",
        }
        chosen, reason = module.choose_fixture([fixture], row)
        self.assertIsNone(chosen)
        self.assertEqual(reason, "ambiguous_or_kickoff_mismatch")

    def test_rejects_ambiguous_pair_without_kickoff(self):
        fixtures = [
            {"fixture": {"id": 1}, "teams": {"home": {"name": "Team A"}, "away": {"name": "Team B"}}},
            {"fixture": {"id": 2}, "teams": {"home": {"name": "Team A"}, "away": {"name": "Team B"}}},
        ]
        chosen, reason = module.choose_fixture(fixtures, {
            "home_team": "Team A", "away_team": "Team B"
        })
        self.assertIsNone(chosen)
        self.assertEqual(reason, "ambiguous_pair_without_kickoff")

    def test_extracts_only_yes_quotes_and_preserves_bookmaker(self):
        payload = {"response": [{
            "fixture": {"id": 123},
            "bookmakers": [{
                "id": 8, "name": "Bet365",
                "bets": [{
                    "name": "Both Teams To Score",
                    "values": [
                        {"value": "Yes", "odd": "1.87"},
                        {"value": "No", "odd": "1.95"},
                        {"value": "Yes", "odd": "N/A"},
                    ],
                }],
            }],
        }]}
        self.assertEqual(module.extract_yes(payload), [{
            "decimal_odds": 1.87,
            "bookmaker": "Bet365",
            "bookmaker_id": 8,
            "provider_fixture_id": 123,
            "market_name": "Both Teams To Score",
            "provider_updated_at": None,
        }])

    def test_no_quote_is_not_invented_when_market_missing(self):
        self.assertEqual(module.extract_yes({"response": []}), [])


if __name__ == "__main__":
    unittest.main()
