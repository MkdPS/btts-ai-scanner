import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.individual_certification import bound, verify

class DenmarkTwoHistoricalExceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_exact_two_certifications(self):
        for club,team in [("AGF","t_0rrO78"),("Nordsjælland","t_4L4qT5")]:
            with self.subTest(club=club):
                d=dossier("DK",1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual(d["certified_level"],"TOP4")
                self.assertTrue(bound(d,"l_49Zmno",team))
                self.assertFalse(bound(d,"l_49Zmno","wrong"))
                self.assertFalse(dossier("DK",1,club,"2026/2027","2026-12-28",self.data)["certified"])
                tampered=copy.deepcopy(d)
                tampered["sporting_context_observations"].pop()
                self.assertIsNone(verify(tampered,self.data[6],"2026-12-29"))
                registry=copy.deepcopy(self.data[6])
                record=next(r for r in registry["clubs"] if r["country"]=="DK" and r["club"]==club)
                record["ten_year_ranks"][0][1]=99
                self.assertIsNone(verify(d,registry,"2026-12-29"))
