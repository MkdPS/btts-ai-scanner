import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy import opponent_profiles


class SpainGermanyQualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load()

    def test_complete_lists_positive_and_negative_evidence(self):
        for country, name, years in (
            ("ES", "Osasuna", [2023]), ("ES", "Rayo Vallecano", [2025]),
            ("ES", "Real Madrid", list(range(2021, 2026))),
            ("ES", "Celta Vigo", [2025]), ("DE", "Mainz 05", [2025]),
            ("DE", "Hoffenheim", [2024]), ("DE", "Union Berlin", [2021, 2022, 2023]),
            ("DE", "Bayern München", list(range(2021, 2026))),
        ):
            d = dossier(country, 1, name, "2026/2027", "2026-12-28", self.ds)
            q = d["european_qualification_coverage"]
            self.assertEqual([r["season_start"] for r in q], list(range(2021, 2026)), name)
            self.assertEqual([r["season_start"] for r in q if r["listed_qualified"]], years, name)
            self.assertTrue(all(r["reviewed_date"] == "2026-12-28" for r in q))
            self.assertEqual(d["ordinary_opponent_profile"] is not None, name not in ("Real Madrid", "Bayern München"), name)
        self.assertEqual(dossier("ES", 1, "Getafe", "2026/2027", "2026-12-27", self.ds)["european_qualification_coverage"], [])

    def test_three_automatic_opponents_exactly_bound(self):
        for country, name, league, team in (
            ("ES", "Getafe", "l_0ErfuF", "t_3i7zAH"),
            ("DE", "Augsburg", "l_1Isor4", "t_14USF9"),
            ("DE", "Borussia Mönchengladbach", "l_1Isor4", "t_2g37DO"),
        ):
            d = dossier(country, 1, name, "2026/2027", "2026-12-28", self.ds)
            p = d["ordinary_opponent_profile"]
            self.assertIsNotNone(p, name)
            self.assertEqual(p["classification"], "HORS_TOP", name)
            self.assertFalse(p["weak_opponent_automatically"], name)
            self.assertFalse(d["certified"], name)
            self.assertTrue(opponent_profiles.bound(d, league, team, "2026/2027"), name)
            self.assertFalse(opponent_profiles.bound(d, league, "invalid", "2026/2027"), name)

    def test_expert_approved_valencia_not_reclassified_automatically(self):
        d = dossier("ES", 1, "Valencia", "2026/2027", "2026-12-28", self.ds)
        self.assertEqual(d["user_expert_validation"]["expert_classification"], "HORS_TOP")
        self.assertTrue(d["final_rank_market_review_ready"])
        self.assertEqual(d["ordinary_opponent_profile"]["classification"], "HORS_TOP")
        self.assertEqual(d["ordinary_opponent_profile"]["profile_basis"], "user_approved_es_de_fourteen_2026-12-28")
        self.assertFalse(d["certified"])
