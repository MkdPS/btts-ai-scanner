import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.individual_certification import bound, verify

class GreeceIsraelTwoHistoricalExceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_exact_two_certifications(self):
        for country,club,league,team in [("GR","Aris Thessaloniki","l_3xwVF2","t_48GNlO"),("IL","Beitar Jerusalem","l_16Sq13","t_2W4Cwa")]:
            with self.subTest(club=club):
                d=dossier(country,1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual(d["certified_level"],"TOP4")
                self.assertTrue(bound(d,league,team))
                self.assertFalse(bound(d,league,"wrong"))
                self.assertFalse(dossier(country,1,club,"2026/2027","2026-12-28",self.data)["certified"])
                tampered=copy.deepcopy(d)
                tampered["sporting_context_observations"].pop()
                self.assertIsNone(verify(tampered,self.data[6],"2026-12-29"))
                registry=copy.deepcopy(self.data[6])
                record=next(r for r in registry["clubs"] if r["country"]==country and r["club"]==club)
                record["ten_year_divisional_history"][0]["division"]=99
                self.assertIsNone(verify(d,registry,"2026-12-29"))
