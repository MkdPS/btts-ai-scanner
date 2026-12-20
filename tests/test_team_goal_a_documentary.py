"""Regression tests for the separate documentary pipeline."""
import copy
import json
from pathlib import Path
import unittest

from experiments.team_goal_a.documentary import validate_registry, dossier, summary

ROOT=Path(__file__).resolve().parents[1]/"experiments"/"team_goal_a"
def read(name):return json.loads((ROOT/name).read_text(encoding="utf-8"))

class DocumentaryTests(unittest.TestCase):
    def setUp(self):
        self.registry=read("qualification_registry.json")
        self.queue=read("review_queue.json")
        self.stakes=read("context_evidence.json")

    def test_cup_only_not_league_right(self):
        seasons=validate_registry(self.registry)
        self.assertNotIn("Arsenal",seasons[2019]["uel"])
        self.assertEqual(len(seasons[2024]["ucl"]),5)
        self.assertNotIn("Tottenham Hotspur",seasons[2024]["ucl"])
        bad=copy.deepcopy(self.registry)
        bad["seasons"][1]["uel"].append("Arsenal")
        with self.assertRaises(ValueError):validate_registry(bad)

    def test_dossier_is_point_in_time_and_five_seasons(self):
        seasons=validate_registry(self.registry)
        members={(y,1):{"Liverpool"} for y in range(2018,2023)}
        d=dossier("Liverpool",2023,"2023-08-11",seasons,members)
        self.assertEqual(len(d["seasons"]),5)
        self.assertEqual(d["ucl_rights"],4)
        self.assertEqual(d["documentary_level"],2)
        self.assertIsNone(dossier("Liverpool",2023,"2023-05-27",seasons,members))
        del members[2020,1]
        self.assertIsNone(dossier("Liverpool",2023,"2023-08-11",seasons,members))

    def test_queue_without_target_outcomes(self):
        rows=self.queue["records"]
        self.assertEqual(len(rows),len({r["id"] for r in rows}))
        self.assertTrue(rows)
        banned={"score","result","outcome","goals","odds","prediction","target_result","target_goals","home_goals","away_goals","half_time_score"}
        for r in rows:
            self.assertFalse(banned.intersection(r))
            self.assertLess(r["previous_day"],r["day"])
            self.assertIn(r["previous_result"],("draw","loss"))
            self.assertFalse(r["eligible_for_production"])
            self.assertEqual(r["review_status"],"awaiting_pre_match_stakes")
            d,o=r["target_evidence"],r["opponent_evidence"]
            self.assertLess(d["documentary_level"],o["documentary_level"])
            self.assertIn(d["documentary_level"],(1,2) if r["side"]=="away" else (1,2,3))
            for team in (d,o):
                self.assertEqual([x["season"] for x in team["seasons"]],list(range(r["season"]-5,r["season"])))

    def test_frozen_summary_and_causal_context(self):
        d=summary(self.registry,self.queue,self.stakes)
        self.assertEqual(d,read("documentary_report.json"))
        self.assertEqual(d["production_selections"],0)
        self.assertEqual(d["strict_added"],0)
        self.assertGreater(d["context_documented_count"],0)
        invalid=copy.deepcopy(self.stakes)
        row=next(r for r in self.queue["records"] if r["id"]==invalid[0]["id"])
        invalid[0]["published_date"]=row["day"]
        with self.assertRaises(ValueError):summary(self.registry,self.queue,invalid)
        with self.assertRaises(ValueError):summary(self.registry,self.queue,self.stakes+self.stakes)

if __name__=="__main__":unittest.main()
