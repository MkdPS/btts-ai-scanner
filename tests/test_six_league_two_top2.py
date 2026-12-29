import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.individual_certification import bound, verify

class SixLeagueTwoTop2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_exact_two_certifications(self):
        for country,club,league,team in [
            ("RO","CFR Cluj","l_0kSJLz","t_11HeMJ"),
            ("IL","Hapoel Beer Sheva","l_16Sq13","t_3A3W9Z"),
        ]:
            with self.subTest(club=club):
                d=dossier(country,1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual(d["certified_level"],"TOP2")
                self.assertTrue(bound(d,league,team))
                self.assertFalse(bound(d,league,"wrong"))
                self.assertFalse(dossier(country,1,club,"2026/2027","2026-12-28",self.data)["certified"])
                tampered=copy.deepcopy(d)
                tampered["sporting_context_observations"].pop()
                self.assertIsNone(verify(tampered,self.data[6],"2026-12-29"))
