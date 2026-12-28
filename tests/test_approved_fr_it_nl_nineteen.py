import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy import opponent_profiles

class ApprovedFranceItalyNetherlandsTests(unittest.TestCase):
    def test_exact_nineteen_user_decisions(self):
        ds = load()
        for country, name, level, league, team in [["FR","Paris Saint-Germain","TOP1","l_3FJFUl","t_41iFW3"],["FR","Lille","TOP3","l_3FJFUl","t_0tnX1I"],["FR","Lyon","TOP3","l_3FJFUl","t_0xMlRV"],["FR","Marseille","TOP2","l_3FJFUl","t_2s2eyG"],["FR","Lens","TOP4","l_3FJFUl","t_38NVJO"],["FR","Rennes","TOP4","l_3FJFUl","t_3Ng6PH"],["IT","Napoli","TOP2","l_0ALvwF","t_2toJRF"],["IT","Lazio","TOP3","l_0ALvwF","t_0KBH0z"],["IT","Roma","TOP3","l_0ALvwF","t_0RhqmW"],["IT","Bologna","HORS_TOP","l_0ALvwF","t_2O0E6I"],["IT","Fiorentina","TOP4","l_0ALvwF","t_3QzSiW"],["IT","Inter","TOP1","l_0ALvwF","t_3CPHHF"],["IT","Milan","TOP2","l_0ALvwF","t_1DYf1D"],["IT","Atalanta","TOP3","l_0ALvwF","t_0r0zEG"],["NL","Ajax","TOP1","l_4H43wr","t_3t08JG"],["NL","AZ Alkmaar","TOP3","l_4H43wr","t_1cDwJb"],["NL","FC Twente","TOP4","l_4H43wr","t_0Q0ym3"],["NL","FC Utrecht","HORS_TOP","l_4H43wr","t_0oYO4I"],["NL","Go Ahead Eagles","HORS_TOP","l_4H43wr","t_0maIeN"]]:
            with self.subTest(club=name):
                d = dossier(country, 1, name, "2026/2027", "2026-12-28", ds)
                self.assertEqual(d["user_expert_validation"]["expert_classification"], level)
                self.assertTrue(d["final_rank_market_review_ready"])
                if level == "HORS_TOP":
                    self.assertTrue(opponent_profiles.bound(d, league, team, "2026/2027"))
                    self.assertFalse(d["ordinary_opponent_profile"]["weak_opponent_automatically"])
                    broken=copy.deepcopy(d)
                    broken["user_expert_validation"]=None
                    self.assertIsNone(opponent_profiles.verify(broken,ds[8],"2026-12-28"))
                else:
                    self.assertEqual(d["user_approved_level"], level)
                    self.assertIsNone(d["ordinary_opponent_profile"])
                older=dossier(country,1,name,"2026/2027","2026-12-27",ds)
                self.assertIsNone(older["user_expert_validation"])
