import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy import individual_certification, opponent_profiles


class ApprovedSpainGermanyBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load()

    def test_exact_fourteen_user_decisions_and_profiles(self):
        for country, name, level, league, team in [["ES","Osasuna","HORS_TOP","l_0ErfuF","t_0HBI4G"],["ES","Rayo Vallecano","HORS_TOP","l_0ErfuF","t_17aOG3"],["ES","Barcelona","TOP1","l_0ErfuF","t_32jSEF"],["ES","Atlético Madrid","TOP2","l_0ErfuF","t_3NIiXl"],["ES","Valencia","HORS_TOP","l_0ErfuF","t_3TftmE"],["ES","Real Madrid","TOP1","l_0ErfuF","t_4NZcri"],["ES","Celta Vigo","HORS_TOP","l_0ErfuF","t_4aQcO7"],["DE","RB Leipzig","TOP2","l_1Isor4","t_0oqUbb"],["DE","Union Berlin","HORS_TOP","l_1Isor4","t_1VWvPZ"],["DE","Bayern München","TOP1","l_1Isor4","t_1cpjqO"],["DE","Borussia Dortmund","TOP2","l_1Isor4","t_386iz1"],["DE","Mainz 05","HORS_TOP","l_1Isor4","t_3pp390"],["DE","Hoffenheim","HORS_TOP","l_1Isor4","t_3xyER9"],["DE","Freiburg","HORS_TOP","l_1Isor4","t_40kQKX"]]:
            with self.subTest(club=name):
                d = dossier(country, 1, name, "2026/2027", "2026-12-28", self.ds)
                self.assertEqual(d["user_expert_validation"]["expert_classification"], level)
                self.assertTrue(d["final_rank_market_review_ready"])
                if level == "HORS_TOP":
                    self.assertFalse(d["certified"])
                    self.assertEqual(d["ordinary_opponent_profile"]["classification"], level)
                    self.assertFalse(d["ordinary_opponent_profile"]["weak_opponent_automatically"])
                    self.assertTrue(opponent_profiles.bound(d, league, team, "2026/2027"))
                    self.assertFalse(opponent_profiles.bound(d, league, "wrong", "2026/2027"))
                else:
                    self.assertEqual(d["certified_level"], level)
                    self.assertTrue(individual_certification.bound(d, league, team))
                    self.assertFalse(individual_certification.bound(d, league, "wrong"))
                    self.assertIsNone(d["ordinary_opponent_profile"])
                older = dossier(country, 1, name, "2026/2027", "2026-12-27", self.ds)
                self.assertFalse(older["certified"])
                self.assertIsNone(older["ordinary_opponent_profile"])

    def test_top_fails_closed_without_uefa_evidence_or_wrong_binding(self):
        d = dossier("DE", 1, "RB Leipzig", "2026/2027", "2026-12-28", self.ds)
        for key in ("sporting_context_observations", "european_qualification_coverage", "season_market_comparisons"):
            broken = copy.deepcopy(d)
            broken[key].pop()
            self.assertIsNone(individual_certification.verify(broken, self.ds[6], "2026-12-28"), key)
        broken = copy.deepcopy(d)
        broken["recorded_decision"]["team_id"] = "wrong"
        self.assertIsNone(individual_certification.verify(broken, self.ds[6], "2026-12-28"))

    def test_ordinary_fails_closed_without_explicit_approval(self):
        d = dossier("ES", 1, "Osasuna", "2026/2027", "2026-12-28", self.ds)
        broken = copy.deepcopy(d)
        broken["user_expert_validation"] = None
        self.assertIsNone(opponent_profiles.verify(broken, self.ds[8], "2026-12-28"))
        broken = copy.deepcopy(d)
        broken["european_qualification_coverage"].pop()
        self.assertIsNone(opponent_profiles.verify(broken, self.ds[8], "2026-12-28"))

    def test_other_eight_remain_unclassified_before_approval(self):
        for country, name in (("DE","Bayer Leverkusen"), ("ES","Real Betis"),
                ("ES","Villarreal"), ("ES","Real Sociedad"), ("DE","Eintracht Frankfurt"),
                ("ES","Athletic Club"), ("DE","VfB Stuttgart"), ("ES","Sevilla")):
            d = dossier(country, 1, name, "2026/2027", "2026-12-27", self.ds)
            self.assertIsNone(d["user_expert_validation"])
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])

    def test_exact_eight_new_decisions(self):
        for country, name, level, league, team in [["DE","Bayer Leverkusen","TOP2","l_1Isor4","t_2lHR8t"],["ES","Real Betis","TOP3","l_0ErfuF","t_0HSzvM"],["ES","Villarreal","TOP4","l_0ErfuF","t_4SV4jg"],["ES","Real Sociedad","TOP3","l_0ErfuF","t_1hKtUw"],["DE","Eintracht Frankfurt","TOP3","l_1Isor4","t_0acTGj"],["ES","Athletic Club","TOP4","l_0ErfuF","t_3kZPrE"],["DE","VfB Stuttgart","HORS_TOP","l_1Isor4","t_0iJNOA"],["ES","Sevilla","HORS_TOP","l_0ErfuF","t_4XayA9"]]:
            with self.subTest(club=name):
                d = dossier(country, 1, name, "2026/2027", "2026-12-28", self.ds)
                self.assertEqual(d["user_expert_validation"]["expert_classification"], level)
                if level == "HORS_TOP":
                    self.assertTrue(opponent_profiles.bound(d, league, team, "2026/2027"))
                    self.assertFalse(d["ordinary_opponent_profile"]["weak_opponent_automatically"])
                else:
                    self.assertEqual(d["certified_level"], level)
                    self.assertTrue(individual_certification.bound(d, league, team))
                    self.assertIsNone(d["ordinary_opponent_profile"])

    def test_exception_fails_closed(self):
        d = dossier("ES", 1, "Real Sociedad", "2026/2027", "2026-12-28", self.ds)
        for key in ("sporting_context_observations", "european_qualification_coverage", "season_market_comparisons"):
            broken = copy.deepcopy(d)
            broken[key].pop()
            self.assertIsNone(individual_certification.verify(broken, self.ds[6], "2026-12-28"), key)
        broken = copy.deepcopy(d)
        broken["recorded_decision"]["historical_exception"] = False
        self.assertIsNone(individual_certification.verify(broken, self.ds[6], "2026-12-28"))
