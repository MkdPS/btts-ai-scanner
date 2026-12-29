import unittest
import copy
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.opponent_profiles import bound

class AliasRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()

    def test_exact_profiles_recovered_without_weak_opponent_or_activation(self):
        for country, name, league, tid, ranks in [
            ("GR","Atromitos","l_3xwVF2","t_27hFVh",[12,8,11,7,9]),
            ("GR","NFC Volos","l_3xwVF2","t_3AH224",[10,6,12,11,8]),
            ("RO","Botoșani","l_0kSJLz","t_2AlLmq",[8,11,14,12,10]),
            ("IL","Bnei Sakhnin","l_16Sq13","t_1IswJk",[6,9,6,10,11]),
        ]:
            with self.subTest(club=name):
                d=dossier(country,1,name,"2026/2027","2026-12-29",self.data)
                p=d["ordinary_opponent_profile"]
                self.assertEqual(p["five_final_ranks"],ranks)
                self.assertEqual(len(p["five_market_ranks"]),5)
                self.assertTrue(all(4<a<=b for a,b in p["five_market_ranks"]))
                self.assertEqual(p["listed_qualified_years"],[])
                self.assertTrue(bound(d,league,tid,"2026/2027"))
                self.assertFalse(p["weak_opponent_automatically"])
                self.assertFalse(d["certified"])
    def test_comparative_data_does_not_infer_category(self):
        # Without the explicit delegated historical/CAF review, the same
        # comparative data alone must still not infer a category.
        data=copy.deepcopy(self.data)
        data[8].pop("south_africa_delegated_review", None)
        for country,name in [("RO","Rapid Bucureşti"),("ZA","TS Galaxy")]:
            with self.subTest(club=name):
                d=dossier(country,1,name,"2026/2027","2026-12-29",data)
                self.assertTrue(d["final_rank_market_review_ready"])
                self.assertIsNone(d["recorded_decision"])
                self.assertIsNone(d["ordinary_opponent_profile"])
                self.assertFalse(d["certified"])
