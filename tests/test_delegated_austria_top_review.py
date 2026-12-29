import copy
import unittest
from datetime import datetime, timezone
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build
from experiments.academy import individual_certification, delegated_top_review

class DelegatedAustriaTopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def d(self, name, cutoff="2026-12-29", season="2026/2027"):
        return dossier("AT",1,name,season,cutoff,self.data)

    def test_strict_delegated_profiles(self):
        for name,(level,league,team) in delegated_top_review.BINDINGS.items():
            d=self.d(name)
            self.assertEqual(d["certified_level"],level)
            self.assertIsNone(d["user_approved_level"])
            self.assertIsNone(d["user_expert_validation"])
            self.assertTrue(individual_certification.bound(d,league,team))
            self.assertFalse(individual_certification.bound(d,league,"wrong"))
            self.assertEqual(d["individual_certification"]["decision_authority"],"delegated_review_not_explicit_user_approval")
            self.assertFalse(self.d(name,"2026-12-28")["certified"])
            self.assertFalse(self.d(name,season="2027/2028")["certified"])
            self.assertEqual(d["division_transition_coverage_years"],[2022,2023,2024,2025])
        for name in ("Austria Wien","Rapid Wien","LASK","Wolfsberger AC","SK Sturm Graz II"):
            self.assertFalse(self.d(name)["certified"])

    def test_faults_fail_closed(self):
        base=self.d("Sturm Graz")
        for fault in ("rank","market","qualification","campaign","transition","decision","duplicate"):
            d=copy.deepcopy(base); a=copy.deepcopy(self.data[6]["delegated_top_review"])
            if fault=="rank": d["secondary_final_observations"][0]["rank"]=3
            elif fault=="market": d["season_market_comparisons"][0]["rank_min"]=5
            elif fault=="qualification": d["european_qualification_coverage"].pop()
            elif fault=="campaign": d["sporting_context_observations"].pop()
            elif fault=="transition": d["historical_division_path"][0]["division"]=2
            elif fault=="decision": d["automatic_opponent_decision_hold"]=True
            elif fault=="duplicate": a["clubs"].append(a["clubs"][-1])
            self.assertIsNone(delegated_top_review.verify(d,a,"2026-12-29"),fault)

    def test_report_and_mixed_division_paths(self):
        now=datetime(2026,12,29,10,tzinfo=timezone.utc)
        teams={tid:{"team_name":name} for name,(_,_,tid) in delegated_top_review.BINDINGS.items()}
        scope={"rows":[dict(country="AT",division=1,provider_id="l_3zsMpo",status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{"l_3zsMpo":{"league_id":"l_3zsMpo","season":"2026/2027","teams":teams}}}
        report=build(scope,cache,now,self.data)
        self.assertEqual(report["certified_clubs"],2)
        self.assertEqual(report["summary"]["coverage"]["delegated_top"],2)
        self.assertFalse(report["production_activation"])
        for name in ("Ried","Grazer AK","Austria Lustenau"):
            self.assertEqual(len(self.d(name)["historical_division_path"]),5)
            self.assertTrue(self.d(name)["documented_other_division_years"])
            self.assertFalse(self.d(name)["certified"])
