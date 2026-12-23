import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.focus_report import cohort

class FocusTests(unittest.TestCase):
    def test_home_two_methods_only(self):
        text = TestClient(app).get("/").text
        self.assertIn("+0,5 TOP",text)
        self.assertIn("LDEM",text)
        self.assertNotIn("BTTS",text)
        self.assertNotIn("/api/scan/results",text)
    def test_strict_filter_and_no_false_zero(self):
        row={"match_id":"1","league":"D1","home_team":"H","away_team":"A","kickoff_datetime_utc":"2026-12-22T18:00:00Z","outcome":True,"strict_reviewed":True}
        report={"rows":[row,dict(row,match_id="2",strict_reviewed=False)],"strict":{"total":1,"won":1,"lost":0,"pending":0}}
        e={"status":"ok","queue_status":"ok"}
        c=cohort("ldem","D1",e,report,reviewed_flag=True)
        self.assertEqual(len(c["rows"]),1)
        self.assertEqual(c["stats"]["hit_rate"],1)
        self.assertIsNone(cohort("ldem","D1",{},None)["stats"])
        report["strict"]["won"]=2
        self.assertEqual(cohort("ldem","D1",e,report,reviewed_flag=True)["status"],"unavailable")
    def test_stale_queue(self):
        report={"rows":[],"strict":{"total":0,"won":0,"lost":0,"pending":0}}
        self.assertEqual(cohort("team_goal","D1",{"status":"ok","queue_status":"stale"},report)["status"],"stale")
