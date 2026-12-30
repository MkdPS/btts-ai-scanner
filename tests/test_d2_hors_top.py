import copy
import unittest
from datetime import datetime, timezone
from experiments.academy import d2_hors_top, opponent_profiles
from experiments.academy.structural_coverage_v3 import build
from experiments.academy.structural_dossiers_v3 import ROOT, dossier, load


class D2HorsTopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds=load()
        cls.registry=d2_hors_top.load(ROOT)

    def test_auto_rule_resolves_exact_six_documented_profiles(self):
        for row in self.registry["archive"]["clubs"]:
            d=dossier(row["country"],2,row["club"],"2026/2027",d2_hors_top.DATE,self.ds)
            p=d["ordinary_opponent_profile"]
            self.assertEqual(p["classification"],"HORS_TOP",row["club"])
            self.assertEqual(p["profile_basis"],d2_hors_top.REF)
            self.assertFalse(p["weak_opponent_automatically"])
            self.assertFalse(p["match_admission"])
            self.assertFalse(d["certified"])
            self.assertIsNone(d["certified_level"])
            self.assertTrue(opponent_profiles.bound(d,row["league_id"],row["team_id"],row["season"]))
            self.assertFalse(opponent_profiles.bound(d,row["league_id"],"wrong",row["season"]))
            self.assertIsNone(dossier(row["country"],2,row["club"],"2026/2027","2026-12-29",self.ds)["ordinary_opponent_profile"])
            self.assertIsNone(dossier(row["country"],2,row["club"],"2027/2028","2027-07-01",self.ds)["ordinary_opponent_profile"])

    def test_no_historical_exception_imputation_or_automatic_weakness(self):
        for country,club in (("EN","Stoke City"),("EN","Swansea City"),("EN","Middlesbrough"),
                             ("DE","Hannover 96"),("DE","1. FC Nürnberg"),("FR","Grenoble"),
                             ("ES","Eibar"),("ES","Real Burgos CF")):
            d=dossier(country,2,club,"2026/2027",d2_hors_top.DATE,self.ds)
            self.assertIsNone(d["ordinary_opponent_profile"],club)

    def test_changed_evidence_does_not_pass(self):
        d=dossier("EN",2,"Queens Park Rangers","2026/2027",d2_hors_top.DATE,self.ds)
        for reason in ("promotion","market","duplicate","exception","d1","missing","recorded"):
            altered=copy.deepcopy(d); reg=copy.deepcopy(self.registry)
            if reason=="promotion":
                (altered["official_final_observations"]+altered["secondary_final_observations"])[0]["rank"]=6
            elif reason=="market":
                altered["season_market_comparisons"][0]["rank_min"]=4
            elif reason=="duplicate":
                reg["archive"]["clubs"].append(copy.deepcopy(reg["archive"]["clubs"][0]))
            elif reason=="exception":
                reg["archive"]["clubs"][0]["historical_exception"]=True
            elif reason=="d1":
                reg["archive"]["clubs"][0]["older_history"][0]["division"]=1
            elif reason=="missing":
                reg["promotion_rules"].pop(("EN",2021))
            else:
                altered["recorded_decision"]={"status":"candidate"}
            self.assertIsNone(d2_hors_top.verify(altered,reg,d2_hors_top.DATE),reason)

    def test_coverage_counts_documented_not_top_or_matches(self):
        now=datetime(2026,12,30,9,tzinfo=timezone.utc)
        teams={"t_19qFjE":{"team_name":"Queens Park Rangers"},
               "t_3KJoux":{"team_name":"Preston North End"},
               "wrong":{"team_name":"Blackburn Rovers"}}
        scope={"rows":[dict(country="EN",division=2,provider_id="l_4DWyTT",status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{"l_4DWyTT":{"league_id":"l_4DWyTT","season":"2026/2027","teams":teams}}}
        r=build(scope,cache,now,self.ds)
        self.assertEqual((r["resolved_profiles"],r["documented_opponents"],r["certified_clubs"]),(2,2,0))
        self.assertFalse(r["production_activation"])
        self.assertEqual(r["summary"]["coverage"]["automatic_hors_top"],2)
        self.assertEqual(r["d2_promotion_rules_coverage"]["clubs_with_all_five_historical_rules"],3)
        self.assertEqual(r["d2_documentary_review_statuses"],{"five_d2_seasons_ready_for_equivalence_review":1})
