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
