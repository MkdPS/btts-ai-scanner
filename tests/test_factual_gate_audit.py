import unittest
from collections import Counter
from datetime import datetime, timezone, timedelta
from experiments.academy.factual_gate_audit import record, mark, variant, form_summary
NOW=datetime(2026,12,31,20,tzinfo=timezone.utc)

def fixture():
    return dict(match_id="m_1",league="L",home_team="A",away_team="B",
                kickoff_datetime_utc=(NOW+timedelta(days=1)).isoformat(),
                research_identity=dict(league_id="l",season="2026/2027",home_team_id="a",away_team_id="b"))


class FactualAuditTests(unittest.TestCase):
    def test_exact_identity_and_no_duplicate_or_stale_fixtures(self):
        r=fixture()
        self.assertIsNone(record(r,Counter({"m_1":2}),NOW))
        self.assertIsNone(record({**r,"kickoff_datetime_utc":NOW.isoformat()},Counter({"m_1":1}),NOW))
        e=record(r,Counter({"m_1":1}),NOW)
        self.assertEqual(e["research_identity"],r["research_identity"])
        self.assertEqual(e["variants"],[])
        mark(e,"outside_approved_scope")
        self.assertEqual(e["status"],"outside_approved_scope")

    def test_failed_unknown_and_passed_are_distinct(self):
        e=variant("team_goal","home",{"previous_setback":False,"recurrence":None,"venue":True})
        self.assertEqual(e["factual_status"],"failed")
        self.assertEqual(e["failed"],["previous_setback"])
        self.assertEqual(e["unknown"],["recurrence"])
        self.assertFalse(e["admission_use"])
        self.assertEqual(variant("ldem","away",{"a":None})["factual_status"],"unknown")
        self.assertEqual(variant("team_goal","away",{"a":True})["factual_status"],"passed")

    def test_summary_retains_sample_and_last_match_without_claiming_success(self):
        w=dict(sample_size=2,goals_for=3,goals_against=1,scored_matches=2,conceded_matches=1,
               win=1,draw=1,loss=0,matches=[dict(match_id="x",date="2026-12-29",
               venue="away",result="draw",goals_for=1,goals_against=1)])
        both={side:dict(last_five=w,venue_last_five=w) for side in ("home","away")}
        result=form_summary(both)
        self.assertEqual(result["home"]["last_five"]["sample_size"],2)
        self.assertEqual(result["away"]["last_match"]["result"],"draw")
        self.assertNotIn("matches",result["home"]["last_five"])
