import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy import individual_certification

class FrenchApprovedClubsTest(unittest.TestCase):
    def test_exact_approved_exceptions(self):
        ds = load()
        for name, level, team in [("Monaco", "TOP3", "t_13gLEF"), ("Nice", "TOP4", "t_0QUJ2Y")]:
            with self.subTest(club=name):
                before = dossier("FR", 1, name, "2026/2027", "2026-12-27", ds)
                self.assertFalse(before["certified"])
                d = dossier("FR", 1, name, "2026/2027", "2026-12-28", ds)
                self.assertEqual(d["certified_level"], level)
                self.assertTrue(individual_certification.bound(d, "l_3FJFUl", team))
                for key in ("sporting_context_observations", "season_market_comparisons", "secondary_final_observations"):
                    broken = copy.deepcopy(d)
                    broken[key].pop()
                    self.assertIsNone(individual_certification.verify(broken, ds[6], "2026-12-28"), key)
