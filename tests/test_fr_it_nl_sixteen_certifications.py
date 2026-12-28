import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy import individual_certification

class FrenchItalianDutchCertificationsTest(unittest.TestCase):
    def test_sixteen_exact_certificates(self):
        ds = load()
        for country, name, level, league, team in [["FR","Paris Saint-Germain","TOP1","l_3FJFUl","t_41iFW3"],["FR","Lille","TOP3","l_3FJFUl","t_0tnX1I"],["FR","Lyon","TOP3","l_3FJFUl","t_0xMlRV"],["FR","Marseille","TOP2","l_3FJFUl","t_2s2eyG"],["FR","Lens","TOP4","l_3FJFUl","t_38NVJO"],["FR","Rennes","TOP4","l_3FJFUl","t_3Ng6PH"],["IT","Napoli","TOP2","l_0ALvwF","t_2toJRF"],["IT","Lazio","TOP3","l_0ALvwF","t_0KBH0z"],["IT","Roma","TOP3","l_0ALvwF","t_0RhqmW"],["IT","Fiorentina","TOP4","l_0ALvwF","t_3QzSiW"],["IT","Inter","TOP1","l_0ALvwF","t_3CPHHF"],["IT","Milan","TOP2","l_0ALvwF","t_1DYf1D"],["IT","Atalanta","TOP3","l_0ALvwF","t_0r0zEG"],["NL","Ajax","TOP1","l_4H43wr","t_3t08JG"],["NL","AZ Alkmaar","TOP3","l_4H43wr","t_1cDwJb"],["NL","FC Twente","TOP4","l_4H43wr","t_0Q0ym3"]]:
            with self.subTest(club=name):
                d = dossier(country, 1, name, "2026/2027", "2026-12-28", ds)
                self.assertEqual(d["certified_level"], level)
                self.assertTrue(individual_certification.bound(d, league, team))
                self.assertFalse(individual_certification.bound(d, league, "wrong"))
                self.assertFalse(dossier(country,1,name,"2026/2027","2026-12-27",ds)["certified"])

    def test_ranks_and_evidence_fail_closed(self):
        ds = load()
        d = dossier("FR", 1, "Rennes", "2026/2027", "2026-12-28", ds)
        for key in ("sporting_context_observations", "european_qualification_coverage", "season_market_comparisons", "secondary_final_observations"):
            broken = copy.deepcopy(d)
            broken[key].pop()
            self.assertIsNone(individual_certification.verify(broken,ds[6],"2026-12-28"),key)
        reg=copy.deepcopy(ds[6])
        h=next(v for v in reg["fr_it_nl_review"]["clubs"] if v["club"]=="Rennes")
        h["history"][0]["rank"]=1
        self.assertIsNone(individual_certification.verify(d,reg,"2026-12-28"))
        for name, country, count in (("Lens","FR",4),("FC Twente","NL",1)):
            d=dossier(country,1,name,"2026/2027","2026-12-28",ds)
            h=d["individual_certification"]["ten_year_divisional_history"]
            self.assertEqual(sum(v["division"]==2 for v in h),count)
        ajax=dossier("NL",1,"Ajax","2026/2027","2026-12-28",ds)
        h=ajax["individual_certification"]["ten_year_divisional_history"]
        self.assertEqual(h[3]["status"],"abandoned_standings")
