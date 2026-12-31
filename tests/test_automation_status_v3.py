import copy
import unittest
from datetime import datetime, timedelta, timezone
from experiments.academy import automation_status_v3 as mod

NOW=datetime(2026,12,31,17,tzinfo=timezone.utc)
KEY="fixture|team_goal|home"
def fixture():
    r=dict(kickoff_datetime_utc=(NOW+timedelta(minutes=50)).isoformat(),
           research_identity=dict(league_id="l",season="2026/2027",home_team_id="h",away_team_id="a"))
    return {"observations":{KEY:{"row":r}}}, {"scan_generated_at":(NOW-timedelta(minutes=5)).isoformat()}

class AutomationStatusTests(unittest.TestCase):
    def test_existing_fresh_scan_records_and_deduplicates(self):
        state,work=fixture()
        mod.update_rechecks(state,work,{KEY},True,NOW)
        r=state["prematch_rechecks"][KEY]
        self.assertEqual(r["status"],"verified")
        self.assertEqual(mod.check_status(KEY,state["observations"][KEY]["row"],state,NOW)["status"],"verified")
        snap=copy.deepcopy(state)
        mod.update_rechecks(state,work,{KEY},True,NOW+timedelta(minutes=5))
        self.assertEqual(state,snap)
        mod.update_rechecks(state,work,set(),True,NOW+timedelta(minutes=6))
        self.assertEqual(state["prematch_rechecks"][KEY]["status"],"not_confirmed")

    def test_no_fresh_or_late_recheck(self):
        state,work=fixture()
        work["scan_generated_at"]=(NOW-timedelta(minutes=20)).isoformat()
        mod.update_rechecks(state,work,{KEY},True,NOW)
        self.assertEqual(state["prematch_rechecks"][KEY]["status"],"fresh_scan_unavailable")
        snap=copy.deepcopy(state)
        work["scan_generated_at"]=(NOW+timedelta(minutes=40)).isoformat()
        mod.update_rechecks(state,work,{KEY},True,NOW+timedelta(minutes=40))
        self.assertEqual(snap,state)
        mod.update_rechecks(state,work,{KEY},True,NOW+timedelta(days=1))
        self.assertEqual(snap,state)

    def test_no_backdating_or_identity_rewrite(self):
        state,work=fixture()
        mod.update_rechecks(state,work,{KEY},True,NOW)
        state["prematch_rechecks"][KEY]["research_identity"]={"league_id":"wrong"}
        with self.assertRaises(ValueError):
            mod.validate_rechecks(state)

    def test_cohorts_and_no_fictitious_roi(self):
        rows=[dict(method="team_goal",division=1,outcome=True,prematch_recheck=dict(status="verified")),
              dict(method="team_goal",division=1,outcome=False,prematch_recheck=dict(status="not_confirmed")),
              dict(method="ldem",division=2,outcome=None)]
        result=mod.performance(rows)
        self.assertEqual(len(result["cohorts"]),4)
        one=result["cohorts"][0]
        self.assertEqual(one["success_rate_percent"],50)
        self.assertEqual(one["final_hour_verified"]["wins"],1)
        self.assertIsNone(one["theoretical_roi_percent"])
        self.assertIsNone(result["cohorts"][3]["success_rate_percent"])
