import unittest
from experiments.data_quality.cross_source_audit import reference, report
class CrossSourceAuditTests(unittest.TestCase):
    def setUp(self):
        self.row={"id":"m1","home_team_id":"h","away_team_id":"a","score_home":1,"score_away":0}
    def test_missing_does_not_become_no_goal(self):
        values,status=reference(self.row,{})
        self.assertEqual(status,"missing")
        self.assertIsNone(values["late_goal_75plus"])
    def test_goal_timing_and_duplicate(self):
        goal={"event_type":"goal","minute":75,"minute_added":0,"team_id":"h"}
        values,status=reference(self.row,{"m1":[goal]})
        self.assertTrue(values["late_goal_75plus"])
        self.assertFalse(values["first_half_goal"])
        self.assertEqual(reference(self.row,{"m1":[goal,goal]})[1],"inconsistent")
    def test_missing_review_is_not_agreement(self):
        row={"match_id":"m1","event_consistency":"internally_consistent","normalized_event_consistency":"internally_consistent","pitchapi":reference(self.row,{})[0]}
        result=report({"matches":[row]}, {})
        self.assertEqual(result["sources"]["Sofascore"]["fields"]["final_score"],{"missing":1})
