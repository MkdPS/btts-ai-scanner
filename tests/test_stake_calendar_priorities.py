import copy
import unittest
from datetime import datetime, timedelta, timezone
from experiments.academy.stake_calendar_priorities import build

NOW = datetime(2026, 12, 31, 17, tzinfo=timezone.utc)

def row(method="team_goal", side="home"):
    target = "h" if side=="home" else "a"
    return dict(match_id="m", research_identity=dict(league_id="l",season="2026/2027",home_team_id="h",away_team_id="a"),
                kickoff_datetime_utc=(NOW+timedelta(days=1)).isoformat(), method=method,side=side,
                structural_admission=True,missing=["stake","appropriate_opponent"],stake_gap_precheck=dict(
                    status="potential_gap_calendar_required",admission_use=False,stake_verified=False,
                    league_id="l",season="2026/2027",target_team_id=target,direct_competitor_ids=["b","c"],
                    reviewed_boundaries=[dict(direction="defend",gap_eligible=True,gap_points=1)]))

class CalendarPriorityTests(unittest.TestCase):
    def test_duplicates_and_methods_grouped(self):
        a,b=row(),row("ldem","away")
        b["stake_gap_precheck"]["direct_competitor_ids"]=["b","d"]
        result=build([a,copy.deepcopy(a),b],NOW)
        self.assertEqual(result["unique_fixtures"],1)
        self.assertEqual(result["counts"]["calendar_priority_dossiers"],2)
        self.assertEqual(result["fixtures"][0]["direct_competitor_ids"],["b","c","d"])
        self.assertEqual(len(result["fixtures"][0]["candidates"]),2)
        self.assertFalse(result["admission_use"])
        self.assertEqual(a["missing"],["stake","appropriate_opponent"])

    def test_structure_and_other_holds(self):
        for field,value,reason in (("structural_admission",False,"structure_pending"),
                ("fixture_hold","conflict","other_blocker"),("history_refresh_required",True,"other_blocker")):
            r=row()
            r[field]=value
            result=build([r],NOW)
            self.assertEqual(result["unique_fixtures"],0)
            self.assertEqual(result["counts"][reason],1)

    def test_conflict_and_ldem_gain_not_prioritized(self):
        a,b=row(),row()
        b["research_identity"]["away_team_id"]="other"
        self.assertEqual(build([a,b],NOW)["unique_fixtures"],0)
        a=row("ldem","away")
        a["stake_gap_precheck"]["reviewed_boundaries"][0]["direction"]="gain"
        self.assertEqual(build([a],NOW)["unique_fixtures"],0)

    def test_no_calendar_if_stake_already_verified(self):
        a=row()
        a["missing"].remove("stake")
        self.assertEqual(build([a],NOW)["unique_fixtures"],0)
