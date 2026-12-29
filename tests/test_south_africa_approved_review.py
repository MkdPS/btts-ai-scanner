import copy
import unittest
from datetime import datetime, timezone

from experiments.academy import individual_certification, opponent_profiles, south_africa_review as za
from experiments.academy.structural_coverage_v3 import build
from experiments.academy.structural_dossiers_v3 import dossier, load


class SouthAfricaApprovedReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def dossier(self, name, cutoff=za.DATE, season=za.SEASON):
        return dossier("ZA",1,name,season,cutoff,self.data)

    def test_exact_approved_batch_and_binding(self):
        for name,(tid,level,entries) in za.BATCH.items():
            with self.subTest(club=name):
                d=self.dossier(name)
                self.assertEqual(d["user_expert_validation"]["expert_classification"],level)
                self.assertEqual(d["european_qualification_coverage"],[])
                if level=="HORS_TOP":
                    self.assertFalse(d["certified"])
                    p=d["ordinary_opponent_profile"]
                    self.assertEqual(p["classification"],level)
                    self.assertFalse(p["weak_opponent_automatically"])
                    self.assertTrue(opponent_profiles.bound(d,za.LEAGUE,tid,za.SEASON))
                    self.assertFalse(opponent_profiles.bound(d,za.LEAGUE,"wrong",za.SEASON))
                    self.assertFalse(opponent_profiles.bound(d,za.LEAGUE,tid,"2027/2028"))
                else:
                    self.assertEqual(d["certified_level"],level)
                    p=d["individual_certification"]
                    self.assertEqual(p["historical_exception"],name in za.EXCEPTIONS)
                    self.assertTrue(individual_certification.bound(d,za.LEAGUE,tid))
                    self.assertFalse(individual_certification.bound(d,za.LEAGUE,"wrong"))
                self.assertEqual(p["continental_participation_years"],[y for y,e in zip(za.YEARS,entries) if e])
                self.assertEqual(p["caf_initial_entry_absence_years"],[y for y,e in zip(za.YEARS,entries) if not e])
                self.assertFalse(self.dossier(name,"2026-12-28")["certified"])
                self.assertIsNone(self.dossier(name,"2026-12-28")["ordinary_opponent_profile"])
                self.assertFalse(self.dossier(name,season="2027/2028")["certified"])
                self.assertIsNone(self.dossier(name,season="2027/2028")["ordinary_opponent_profile"])

    def test_incomplete_or_conflicting_evidence_fails_closed(self):
        for name,top in (("Mamelodi Sundowns FC",True),("Sekhukhune United",False)):
            for fault in ("rank","market","caf_entry","campaign","decision","duplicate","no_archive","wrong_country","wrong_transition"):
                with self.subTest(name=name,fault=fault):
                    d=copy.deepcopy(self.dossier(name))
                    e=copy.deepcopy(self.data[6 if top else 8]["south_africa_review"])
                    if fault=="rank":d["secondary_final_observations"][0]["rank"]=99
                    elif fault=="market":d["season_market_comparisons"][0]["rank_min"]=99
                    elif fault=="caf_entry":e["approved"]["caf_entries"].pop()
                    elif fault=="campaign":
                        next(r for r in e["approved"]["clubs"] if r["club"]==name)["positive_campaigns"].pop()
                    elif fault=="decision":d["user_expert_validation"]["team_id"]="wrong"
                    elif fault=="duplicate":e["approved"]["clubs"].append(e["approved"]["clubs"][0] if name=="AmaZulu FC" else next(r for r in e["approved"]["clubs"] if r["club"]==name))
                    elif fault=="no_archive":e={}
                    elif fault=="wrong_country":d["country"]="EN"
                    elif fault=="wrong_transition":d["division_transition_coverage_years"]=[]
                    self.assertIsNone(za.verify(d,e,za.DATE,top=top))

    def test_coverage_counts_but_no_league_or_production_activation(self):
        now=datetime(2026,12,29,12,tzinfo=timezone.utc)
        scope={"rows":[dict(country="ZA",division=1,provider_id=za.LEAGUE,status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{za.LEAGUE:{"league_id":za.LEAGUE,"season":za.SEASON,
            "teams":{tid:{"team_name":name} for name,(tid,_,_) in za.BATCH.items()}}}}
        r=build(scope,cache,now,self.data)
        self.assertEqual(r["certified_clubs"],3)
        self.assertEqual(r["documented_opponents"],4)
        self.assertEqual(r["resolved_profiles"],7)
        self.assertEqual(r["certified_leagues"],0)
        self.assertFalse(r["production_activation"])
        cache["leagues"][za.LEAGUE]["teams"]["wrong"]={"team_name":"Mamelodi Sundowns FC"}
        self.assertEqual(build(scope,cache,now,self.data)["certified_clubs"],2)
