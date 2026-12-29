import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.individual_certification import bound

class SixLeagueThreeTop1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_exact_three_certifications(self):
        for country,club,league,team in [
            ("DK","FC København","l_49Zmno","t_4eCFHQ"),
            ("GR","Olympiacos","l_3xwVF2","t_3rpdJh"),
            ("IL","Maccabi Tel Aviv","l_16Sq13","t_2saIo8"),
        ]:
            with self.subTest(club=club):
                d=dossier(country,1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual(d["certified_level"],"TOP1")
                self.assertTrue(bound(d,league,team))
                self.assertFalse(bound(d,league,"wrong"))
                self.assertFalse(dossier(country,1,club,"2026/2027","2026-12-28",self.data)["certified"])
    def test_campaign_tampering_blocks_certificate(self):
        from experiments.academy.individual_certification import verify
        d=dossier("DK",1,"FC København","2026/2027","2026-12-29",self.data)
        d=copy.deepcopy(d)
        d["sporting_context_observations"].pop()
        self.assertIsNone(verify(d,self.data[6],"2026-12-29"))
