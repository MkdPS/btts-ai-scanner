import unittest
from experiments.academy.protocol_v3 import (
    top_facts, ldem_facts, evaluate, outcome, complementary,
)
from experiments.team_goal_a.backtest import Match


def game(day, team, home, goals, conceded):
    return Match(f"2026-12-{day:02d}", team if home else "X", "X" if home else team,
                 (goals, conceded) if home else (conceded, goals), None)


class CorrectedMethods(unittest.TestCase):
    def setUp(self):
        self.fixture = Match("2026-12-20", "H", "A", (0, 0), None)
        self.h = [game(i, "H", i % 2 == 0, 2, 1) for i in range(1, 11)]
        self.a = [game(i, "A", i % 2 == 0, 2, 1) for i in range(1, 11)]
        self.a[-1] = game(10, "A", False, 1, 1)

    def test_one_setback_either_venue_away_target(self):
        self.assertTrue(all(top_facts(self.fixture, "A", self.a, self.h).values()))
        self.a[-1] = game(10, "A", True, 1, 1)
        self.assertTrue(all(top_facts(self.fixture, "A", self.a, self.h).values()))

    def test_home_target_requires_previous_away(self):
        self.h[-1] = game(10, "H", True, 1, 1)
        self.assertFalse(top_facts(self.fixture, "H", self.h, self.a)["previous_venue_eligible"])
        self.h[-1] = game(10, "H", False, 0, 1)
        self.assertTrue(top_facts(self.fixture, "H", self.h, self.a)["previous_venue_eligible"])

    def test_top_defense_is_relevant_venue_only(self):
        h = [game(i, "H", i % 2 == 0, 2, 0 if i % 2 == 0 else 1) for i in range(1, 11)]
        self.assertFalse(top_facts(self.fixture, "A", self.a, h)["opponent_conceded_four_of_five_at_venue"])
        self.assertIsNone(top_facts(self.fixture, "A", self.a, h[:8])["opponent_conceded_four_of_five_at_venue"])

    def test_ldem_away_setback_and_recurrence(self):
        self.assertTrue(all(ldem_facts(self.fixture, self.h, self.a).values()))
        # Seven or more concentrated goals are not sufficient.
        h = [game(i, "H", i % 2 == 0, 0 if i in (7, 9) else 4, 0) for i in range(1, 11)]
        f = ldem_facts(self.fixture, h, self.a)
        self.assertTrue(f["outsider_seven_goals"])
        self.assertFalse(f["outsider_scored_four_of_five"])
        self.a[-2] = game(9, "A", False, 0, 1)
        self.a[-1] = game(10, "A", False, 0, 1)
        self.assertFalse(ldem_facts(self.fixture, self.h, self.a)["favorite_scored_four_of_five"])

    def test_missing_and_no_cross_method_requirements(self):
        self.assertIsNone(ldem_facts(self.fixture, [], [])["outsider_seven_goals"])
        top = evaluate(self.fixture, "L", "team_goal", "A", self.h, self.a, {"A":"TOP2","H":"OTHER"}, [])
        self.assertEqual(top["status"], "unknown")
        self.assertNotIn("outsider_seven_goals", top["flags"])
        ldem = evaluate(self.fixture, "L", "ldem", "A", self.h, self.a, {"A":"TOP2","H":"OTHER"}, [])
        self.assertNotIn("opponent_conceded_four_of_five_at_venue", ldem["flags"])

    def test_stake_and_outcome(self):
        reviews = [dict(league="L", day=self.fixture.day, home="H", away="A", team="A", criterion="stake",
                        source_url="https://example.org", published_date="2026-12-19", reviewer="test",
                        reason="synthetic", outcome_blinded=True, decision=True, direction="gain",
                        kind="title", concrete_consequence=True, urgent=True)]
        args = (self.h, self.a, {"A":"TOP2","H":"OTHER"}, reviews)
        self.assertTrue(evaluate(self.fixture, "L", "team_goal", "A", *args)["flags"]["stake"])
        self.assertFalse(evaluate(self.fixture, "L", "ldem", "A", *args)["flags"]["stake"])
        for score in ((1,1),(3,1),(1,3)):
            self.assertTrue(outcome("ldem","away",score))
        self.assertFalse(outcome("ldem","away",(0,2)))
        self.assertTrue(outcome("team_goal","away",(3,1)))
        self.assertIsNone(outcome("ldem","away",None))

    def test_complementary_only_strict_superiority_and_missing(self):
        ids = list(range(5))
        pairs = {i: {"possession": [55,45] if i < 4 else [50,50]} for i in ids}
        report = complementary(ids,pairs)
        self.assertTrue(report["possession"]["four_of_five"])
        self.assertIsNone(report["xg"]["four_of_five"])
        pairs[3]["possession"] = [50,50]
        self.assertFalse(complementary(ids,pairs)["possession"]["four_of_five"])
        del pairs[3]
        self.assertIsNone(complementary(ids,pairs)["possession"]["four_of_five"])


if __name__ == "__main__":
    unittest.main()
