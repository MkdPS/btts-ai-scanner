import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.individual_certification import bound, verify

class TurkeyThreeHistoricalExceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_exact_three_certifications(self):
        for club,level,team in [("Beşiktaş","TOP3","t_0QAIlC"),("Başakşehir","TOP4","t_0vXWmF"),("Trabzonspor","TOP3","t_3DwdkH")]:
            with self.subTest(club=club):
                d=dossier("TR",1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual(d["certified_level"],level)
                self.assertTrue(bound(d,"l_0S1uaf",team))
                self.assertFalse(bound(d,"l_0S1uaf","wrong"))
                self.assertFalse(dossier("TR",1,club,"2026/2027","2026-12-28",self.data)["certified"])
                tampered=copy.deepcopy(d)
                tampered["sporting_context_observations"].pop()
                self.assertIsNone(verify(tampered,self.data[6],"2026-12-29"))
                registry=copy.deepcopy(self.data[6])
                record=next(r for r in registry["clubs"] if r["country"]=="TR" and r["club"]==club)
                record["ten_year_ranks"][0][1]=99
                self.assertIsNone(verify(d,registry,"2026-12-29"))
