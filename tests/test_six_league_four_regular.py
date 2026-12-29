import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.individual_certification import bound, verify

class SixLeagueFourRegularTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_exact_four_certifications(self):
        for country,club,level,league,team in [
            ("DK","Brøndby IF","TOP3","l_49Zmno","t_4Mrl3A"),
            ("GR","AEK Athens","TOP2","l_3xwVF2","t_2jeqmO"),
            ("GR","Panathinaikos","TOP3","l_3xwVF2","t_3ImeRW"),
            ("RO","Universitatea Craiova","TOP3","l_0kSJLz","t_2SZyGH"),
        ]:
            with self.subTest(club=club):
                d=dossier(country,1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual(d["certified_level"],level)
                self.assertTrue(bound(d,league,team))
                self.assertFalse(bound(d,league,"wrong"))
                self.assertFalse(dossier(country,1,club,"2026/2027","2026-12-28",self.data)["certified"])
                tampered=copy.deepcopy(d)
                tampered["sporting_context_observations"].pop()
                self.assertIsNone(verify(tampered,self.data[6],"2026-12-29"))
                tampered=copy.deepcopy(d)
                tampered["european_qualification_coverage"][0]["listed_qualified"]=not tampered["european_qualification_coverage"][0]["listed_qualified"]
                self.assertIsNone(verify(tampered,self.data[6],"2026-12-29"))
