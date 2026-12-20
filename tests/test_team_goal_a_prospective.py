import copy
from datetime import datetime, timezone
from pathlib import Path
import json
import unittest
from experiments.team_goal_a.prospective import build_report,validate_entry,structural_level

FIXTURE=Path(__file__).parent/"fixtures"/"team_goal_a_first_observation.json"
class ProspectiveTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads(FIXTURE.read_text())
        self.row=self.data["entries"][0]
        self.before=datetime(2026,12,22,18,0,tzinfo=timezone.utc)
        self.after=datetime(2026,12,23,12,0,tzinfo=timezone.utc)
    def test_source_backed_prior_record(self):
        r=build_report(self.data,self.before)
        self.assertEqual(r["upcoming"],1)
        self.assertEqual(r["production_selections"],0)
        self.assertIsNone(r["rate_pct"])
        self.assertEqual(structural_level(self.row["target_history"]),3)
        self.assertEqual(structural_level(self.row["opponent_history"]),4)
    def test_expired_is_pending_not_loss(self):
        r=build_report(self.data,self.after)
        self.assertEqual(r["pending"],1)
        self.assertEqual(r["lost"],0)
        self.assertIsNone(r["rate_pct"])
    def test_late_observation_rejected(self):
        self.row["observed_at"]=self.row["kickoff_utc"]
        with self.assertRaises(ValueError):validate_entry(self.row)
    def test_wrong_venue_and_previous_win_rejected(self):
        a=copy.deepcopy(self.row);a["previous"]["side"]="home"
        with self.assertRaises(ValueError):validate_entry(a)
        a=copy.deepcopy(self.row);a["previous"]["scored"]=4
        with self.assertRaises(ValueError):validate_entry(a)
    def test_missing_stake_and_incomplete_history_rejected(self):
        a=copy.deepcopy(self.row);a["stake"]["source"]=""
        with self.assertRaises(ValueError):validate_entry(a)
        a=copy.deepcopy(self.row);a["target_history"].pop()
        with self.assertRaises(ValueError):validate_entry(a)
    def test_duplicate_rejected(self):
        self.data["entries"].append(copy.deepcopy(self.row))
        with self.assertRaises(ValueError):build_report(self.data,self.before)
    def test_top3_away_rejected(self):
        self.row["home"],self.row["away"]=self.row["away"],self.row["home"]
        self.row["side"]="away";self.row["previous"]["side"]="home"
        with self.assertRaises(ValueError):validate_entry(self.row)
    def test_result_settled_only_from_verified_final(self):
        self.row["result"]=dict(status="finished",observed_at="2026-12-22T21:00:00Z",target_goals=1,opponent_goals=0,target_ht_goals=None,source="https://example.org/fake-test-only")
        self.assertEqual(build_report(self.data,self.after)["won"],1)
        with self.assertRaises(ValueError):build_report(self.data,self.before)
        self.row["result"]["status"]="live"
        with self.assertRaises(ValueError):build_report(self.data,self.after)

class ContextExtensionTests(unittest.TestCase):
    setUp = ProspectiveTests.setUp
    def top4(self):
        r=copy.deepcopy(self.row)
        r["method_version"]="team-goal-A-top4-1"
        r["top_level"]=4
        for t in r["target_history"]:
            t.update(right="none",rank=15,maintenance_attested=True,
                maintenance_reason="synthetic test only",maintenance_source="https://example.org/test",
                maintenance_as_of="2026-12-19")
        r["disparity"]=dict(reason="synthetic test only",source="https://example.org/test",as_of="2026-12-19")
        return r
    def test_top4_distinct_cohort(self):
        r=self.top4();r["id"]="test-top4";r["home"]=r["target"]="Synthetic club"
        self.data["entries"].append(r)
        report=build_report(self.data,self.before)
        self.assertEqual(report["cohorts"]["team-goal-A-1"]["n"],1)
        self.assertEqual(report["cohorts"]["team-goal-A-top4-1"]["n"],1)
    def test_top4_without_maintenance_or_away_rejected(self):
        r=self.top4();r["target_history"][0].pop("maintenance_attested")
        r["target_history"][1].pop("maintenance_attested")
        with self.assertRaises(ValueError):validate_entry(r)
        r=self.top4();r["side"]="away";r["home"],r["away"]=r["away"],r["home"]
        r["previous"]["side"]="home"
        with self.assertRaises(ValueError):validate_entry(r)
    def test_context_prior_and_missing_data(self):
        self.row["context_history"]=dict(verified_at="2026-12-20T12:00:00Z",target=[],opponent=[])
        report=build_report(self.data,self.before)
        p=report["entries"][0]["context"]["windows"]["10"]["target"]
        self.assertEqual(p["metrics"]["reference"]["n"],0)
        self.assertIsNone(p["metrics"]["reaction"]["rate_pct"])
        self.row["context_history"]["verified_at"]="2026-12-21T12:00:00Z"
        with self.assertRaises(ValueError):validate_entry(self.row)
