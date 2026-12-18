import unittest
from team_goal import Match, TeamGame, score_fixture, audit, PILOT_LEAGUES


class TeamGoalTests(unittest.TestCase):
    def fixtures(self):
        league = next(iter(PILOT_LEAGUES))
        h = [TeamGame(f"2026-10-{i:02}", i % 2 == 1, 2, 0) for i in range(1, 11)]
        h[-1] = TeamGame("2026-10-10", False, 1, 1)
        a = [TeamGame(f"2026-10-{i:02}", i % 2 == 1, 0, 2) for i in range(1, 11)]
        prior = [Match(str(i), "2026-10-01", league, "2026/27", "x", "y", 1, 0) for i in range(30)]
        return h, a, prior

    def test_strong_history(self):
        h, a, prior = self.fixtures()
        pred = score_fixture(h, a, prior, "2026-11-01")
        self.assertEqual(pred["status"], "scored")
        self.assertTrue(pred["passes_score"])
        self.assertTrue(pred["passes_proxy"])
        self.assertFalse(pred["context_available"])
        self.assertIsNone(pred["full_context_selection"])

    def test_insufficient_samples(self):
        h, a, prior = self.fixtures()
        result = score_fixture(h[:4], a, prior, "2026-11-01")
        self.assertEqual(result["status"], "insufficient_history")
        self.assertIsNone(result["score"])

    def test_same_day_is_rejected(self):
        h, a, prior = self.fixtures()
        with self.assertRaises(ValueError):
            score_fixture(h, a + [TeamGame("2026-11-01", False, 0, 1)], prior, "2026-11-01")

    def test_future_league_result_is_rejected(self):
        h, a, prior = self.fixtures()
        m = prior[0]
        with self.assertRaises(ValueError):
            score_fixture(h, a, prior + [Match("future", "2026-11-02", m.league, m.season, "a", "b", 3, 0)], "2026-11-01")

    def test_zero_is_valid_but_missing_is_not(self):
        league = next(iter(PILOT_LEAGUES))
        row = dict(id="1",date="2026-11-01",status="finished",league_id=league,season="2026",home_team_id="a",away_team_id="b",score_home=0,score_away=0)
        self.assertEqual(Match.from_record(row).hg, 0)
        for missing in (None, -1, True, "unknown"):
            with self.assertRaises(ValueError):
                Match.from_record({**row, "score_home": missing})

    def test_audit_outside_pilot_and_duplicates(self):
        league = next(iter(PILOT_LEAGUES))
        row = dict(id="1",date="2026-11-01",status="finished",league_id=league,season="2026",home_team_id="a",away_team_id="b",score_home=0,score_away=0)
        r = audit([row, row, {**row, "id":"2", "league_id":"cup"}])
        self.assertEqual(r["rejected"], {"duplicate":1, "outside_pilot":1})
        self.assertEqual(r["metrics"]["all_home_teams"]["n"],1)
        self.assertEqual(r["metrics"]["statistical_core_75"]["n"],0)
        self.assertIsNone(r["roi"])

    def test_ambiguous_team_same_day_quarantines(self):
        league = next(iter(PILOT_LEAGUES))
        row = dict(id="1",date="2026-11-01",status="finished",league_id=league,season="2026",home_team_id="a",away_team_id="b",score_home=1,score_away=0)
        r = audit([row, {**row, "id":"2", "away_team_id":"c"}])
        self.assertEqual(r["counts"]["quarantined_league_seasons"],1)
        self.assertEqual(r["metrics"]["all_home_teams"]["n"],0)


if __name__ == "__main__":
    unittest.main()
