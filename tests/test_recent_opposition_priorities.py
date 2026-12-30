import copy
import unittest
from test_qualitative_context_v3 import NOW, row
from experiments.academy.qualitative_context_v3 import evaluate
from experiments.academy.recent_opposition_priorities import build

class PriorityTests(unittest.TestCase):
    def candidate(self):
        r=row("team_goal")
        games=r["history_evidence"]["away"]["venue_last_five"]["matches"]
        for g in games[1:]:
            g["opponent_structure"].update(status="unknown",level=None)
        r["automatic_context"]={"disparity":{"decision":True},"qualitative":evaluate(r,NOW,True)}
        return r

    def test_only_unknown_conceded_games_and_read_only(self):
        r=self.candidate()
        report={"status":"fresh","rows":[r,copy.deepcopy(r)]}
        before=copy.deepcopy(report)
        q=build(report,NOW)
        self.assertEqual(len(q),4)
        self.assertTrue(all(len(item["cases"])==1 for item in q))
        self.assertEqual(q[0]["cases"][0]["additional_qualifying_matches_needed"],1)
        self.assertEqual(before,report)

    def test_no_research_if_insufficient_or_not_admitted(self):
        r=self.candidate()
        r["structural_admission"]=False
        self.assertEqual(build({"status":"fresh","rows":[r]},NOW),[])
        r["structural_admission"]=True
        r["automatic_context"]["qualitative"]["opponent_defensive_weakness"]["minimum"]=6
        self.assertEqual(build({"status":"fresh","rows":[r]},NOW),[])
        r["history_refresh_required"]=True
        self.assertEqual(build({"status":"fresh","rows":[r]},NOW),[])

    def test_verified_gap_defers_only_this_fixture(self):
        # The real verifier is exercised in test_context_v3; this tests the queue
        # integration and ensures another candidate remains actionable.
        from unittest.mock import patch
        r=self.candidate()
        other=copy.deepcopy(r)
        other["match_id"]="different"
        with patch("experiments.academy.context_v3.research_deferred_outside_gap",
                   side_effect=lambda candidate,now: candidate["match_id"]==r["match_id"]):
            q=build({"status":"fresh","rows":[r,other]},NOW)
        self.assertEqual(len(q),4)
        self.assertTrue(all(c["match_id"]=="different" for item in q for c in item["cases"]))
