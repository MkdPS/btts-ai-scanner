import itertools
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from experiments.academy.stake_rank_scenarios import calculate
from experiments.academy.independent_stake_projection import project

NOW=datetime(2026,12,31,12,tzinfo=timezone.utc)
KICK="2027-01-02T20:00:00Z"


def pair(h,a,status="not_started"):
    return {"home_team_id":h,"away_team_id":a,"status":status}


class PointScenarioTests(unittest.TestCase):
    def test_exact_bounds_match_exhaustive_result_enumeration(self):
        points={"t":23,"a":20,"b":23,"c":24,"d":17,"e":28,"f":15,"g":29}
        fixtures=[pair("t","a"),pair("b","c"),pair("d","e")]
        result=calculate(points,"t",fixtures)
        for n in (0,1,3):
            outcomes=[]
            for bc,de in itertools.product(((3,0),(1,1),(0,3)),repeat=2):
                new={**points,"t":points["t"]+n,"a":points["a"]+{0:3,1:1,3:0}[n]}
                for k,delta in zip(("b","c","d","e"),(*bc,*de)):
                    new[k]+=delta
                outcomes.append((1+sum(v>new["t"] for k,v in new.items() if k!="t"),
                                 1+sum(v>=new["t"] for k,v in new.items() if k!="t")))
            self.assertEqual(result[str(n)],{"possible_worst_rank_without_tiebreak":max(x[0] for x in outcomes),
                          "possible_best_rank_even_with_adverse_ties":min(x[1] for x in outcomes)})

    def test_omitted_direct_competitor_and_duplicate_club_are_rejected(self):
        points={"t":23,"a":20,"b":23,"c":24}
        self.assertIsNone(calculate(points,"t",[pair("t","a")]))
        self.assertIsNone(calculate(points,"t",[pair("t","a"),pair("a","b")]))
        self.assertIsNone(calculate(points,"t",[pair("t","a","finished"),pair("b","c")]))

    def test_finished_fixture_is_not_counted_twice(self):
        points={"t":23,"a":20,"b":24,"c":23}
        result=calculate(points,"t",[pair("t","a"),pair("b","c","finished")])
        self.assertEqual(result["3"]["possible_best_rank_even_with_adverse_ties"],1)


class ProjectionTests(unittest.TestCase):
    def test_tied_current_ranks_are_never_silently_admitted(self):
        points={"t":23,"a":20,"b":23,"c":24,"d":17,"e":28}
        standings=[{"team_id":k,"points":v} for k,v in points.items()]
        ident={"league_id":"l","season":"2026/2027","home_team_id":"t","away_team_id":"a"}
        candidate={"method":"team_goal","side":"home","target_team_id":"t"}
        priority={**ident,"match_id":"m","kickoff_datetime_utc":KICK,"candidates":[candidate]}
        row={"match_id":"m","research_identity":ident,"method":"team_goal","side":"home","structural_admission":True}
        report={"rows":[row]}
        cards=[{"match_id":i,**pair(h,a,"TIMED"),"matchday":15,"kickoff_datetime_utc":KICK}
               for i,h,a in (("m","t","a"),("m2","b","c"),("m3","d","e"))]
        evidence={"status":"direct_competitor_calendars_agree","admission_use":False,"official":False,
                  "stake_verified":False,"matchday":15,"matched_fixtures":cards}
        gap={"status":"potential_gap_calendar_required","target_team_id":"t","target_rank_min":3,"target_rank_max":4,
             "table_source":"source","observed_at":NOW.isoformat(),
             "reviewed_boundaries":[{"gap_eligible":True,"boundary_rank":3,"gap_points":0,"kind":"europa","direction":"defend"},
             {"gap_eligible":True,"boundary_rank":2,"gap_points":1,"kind":"title","direction":"gain"}]}
        with patch("experiments.academy.independent_stake_projection.table_evidence",
                   return_value=(standings,{},{"basis":"independent_api_reconciled"})), patch(
                   "experiments.academy.independent_stake_projection.gap_evidence",return_value=gap):
            result=project(report,priority,evidence,NOW)[0]
            self.assertFalse(result["reviewed_boundaries"][0]["current_direction_confirmed"])
            self.assertTrue(result["reviewed_boundaries"][1]["current_direction_confirmed"])
            self.assertFalse(result["admission_use"])
            self.assertFalse(result["stake_verified"])
            self.assertNotIn("automatic_context",row)
            self.assertEqual(project(report,priority,{**evidence,"status":"partial_calendar_agreement"},NOW),[])
