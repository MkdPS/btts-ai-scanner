import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "capture_live_odds.py"
spec = importlib.util.spec_from_file_location("capture_live_odds", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LiveOddsCollectorTests(unittest.TestCase):
    def test_normalizes_accents_and_punctuation(self):
        self.assertEqual(module.norm("Wellington Phoenix"), "wellingtonphoenix")
        self.assertEqual(module.norm("Crvena Zvezda"), "crvenazvezda")

    def test_matches_exact_home_away_pair(self):
        fixture = {"teams": {"home": {"name": "Chelsea"}, "away": {"name": "Aston Villa"}}}
        rows = [{"scanner": "BTTS", "score": 82, "home_team": "Chelsea", "away_team": "Aston Villa"}]
        self.assertIs(module.match_selection(fixture, rows), rows[0])

    def test_does_not_match_ambiguous_or_below_threshold_selection(self):
        fixture = {"teams": {"home": {"name": "Chelsea"}, "away": {"name": "Aston Villa"}}}
        rows = [
            {"scanner": "BTTS", "score": 74, "home_team": "Chelsea", "away_team": "Aston Villa"},
            {"scanner": "BTTS", "score": 80, "home_team": "Chelsea", "away_team": "Aston Villa"},
            {"scanner": "BTTS", "score": 82, "home_team": "Chelsea", "away_team": "Aston Villa"},
        ]
        self.assertIsNone(module.match_selection(fixture, rows))

    def test_extracts_only_yes_decimal_prices(self):
        fixture = {"odds": [{"name": "Bet365", "bets": [{"name": "Both Teams To Score", "values": [
            {"value": "Yes", "odd": "1.87"}, {"value": "No", "odd": "1.95"}, {"value": "Yes", "odd": "N/A"}
        ]}]}]}
        self.assertEqual(module.extract_yes(fixture), [("Bet365", 1.87)])

    def test_does_not_invent_bookmaker_when_provider_returns_aggregated_market(self):
        fixture = {"odds": [{"name": "Both Teams To Score", "values": [{"value": "Yes", "odd": "1.91"}]}]}
        self.assertEqual(module.extract_yes(fixture), [("Bookmaker non précisé (flux agrégé)", 1.91)])


if __name__ == "__main__":
    unittest.main()
