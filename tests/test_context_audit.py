import json
from pathlib import Path
import unittest
from experiments.team_goal_a.context_audit import measurement

class ContextAuditTests(unittest.TestCase):
    def test_missing_ht_not_loss(self):
        r=measurement([{"won":True,"first_half":None},{"won":False,"first_half":False}])
        self.assertEqual(r["first_half_known"],1)
        self.assertEqual(r["rate_pct"],50)
        self.assertIsNone(measurement([])["rate_pct"])
    def test_frozen_report_cohorts_partition_baseline(self):
        path=Path(__file__).resolve().parents[1]/"experiments"/"team_goal_a"/"context_report.json"
        r=json.loads(path.read_text())
        self.assertEqual(r["production_selections"],0)
        self.assertEqual(r["mode"],"descriptive_proxy")
        for group in ("team_goal","btts"):
            n=r[group]["baseline"]["n"]
            for v in r[group]["variants"].values():
                self.assertEqual(sum(v[s]["n"] for s in ("confirmed","not_confirmed","insufficient")),n)
        self.assertEqual(r["team_goal"]["baseline"]["n"],18)
        self.assertEqual(r["btts"]["variants"]["four"]["insufficient"]["n"],r["btts"]["baseline"]["n"])
