import copy
import unittest

from experiments.academy import division_transition_evidence as transitions
from experiments.academy.structural_dossiers_v3 import dossier, load


class UAEHistoricalMembershipTests(unittest.TestCase):
    def setUp(self):
        self.data = load()
        self.years = list(range(2021, 2026))

    def test_documented_paths_without_certification(self):
        expected = {
            "Hatta": [(2021,2,6),(2022,2,1),(2023,1,14),(2024,2,5),(2025,2,1)],
            "Al Dhafra": [(2021,1,12),(2022,1,14),(2023,2,7),(2024,2,1),(2025,1,12)],
            "Dubai United": [(2023,2,6),(2024,2,4),(2025,2,2)],
        }
        for club, path in expected.items():
            with self.subTest(club=club):
                d = dossier("AE",1,club,"2026/2027","2026-12-29",self.data)
                self.assertEqual([(r["season_start"],r["division"],r["rank_in_archived_stage"]) for r in d["historical_division_path"]], path)
                self.assertFalse(d["certified"])
                self.assertFalse(d["final_rank_market_review_ready"])
                self.assertIsNone(d["ordinary_opponent_profile"])
                self.assertEqual(d["missing_market_years_unexplained"], [2021,2022] if club=="Dubai United" else [])
        d = dossier("AE",1,"Al Dhafra","2026/2027","2026-12-29",self.data)
        self.assertEqual([(r["from_division"],r["to_division"]) for r in d["division_transition_observations"]],[(1,2),(2,1)])
        self.assertTrue(all(not r["administrative_cause_verified"] for r in d["division_transition_observations"]))

    def test_cutoff_and_distinct_clubs(self):
        h = self.data[0]
        self.assertEqual(transitions.membership_path(h,"AE",{"Hatta"},self.years,"2026-12-28"),[])
        self.assertEqual(transitions.membership_path(h,"AE",{"Dubai City","Dubai United"},self.years,"2026-12-29"),[])
        self.assertEqual(transitions.membership_path(h,"AE",{"Dhafra","Al-Dahra"},self.years,"2026-12-29"),[])
        self.assertEqual(transitions.membership_path(h,"AE",{"Khor Fakkan","Al-Khaleej"},self.years,"2026-12-29"),[])
        d = dossier("AE",1,"Khorfakkan","2026/2027","2026-12-29",self.data)
        self.assertEqual([x["division"] for x in d["historical_division_path"]],[1]*5)

    def test_incomplete_or_unverified_correction_fails_closed(self):
        h = copy.deepcopy(self.data[0])
        t = next(t for _,_,t in h[("AE",2)] if t["season_start"]==2021)
        del t["rank_correction"]
        self.assertIsNone(transitions._table(h,"AE",2,2021,"2026-12-29"))
        t = next(t for _,_,t in h[("AE",2)] if t["season_start"]==2023)
        t["rows"].pop()
        self.assertIsNone(transitions._table(h,"AE",2,2023,"2026-12-29"))
        actual=transitions._table(self.data[0],"AE",2,2023,"2026-12-29")
        self.assertEqual(actual[1]["roster_caveat"],"Ramms_withdrew_unranked")
        self.assertNotIn("Ramms",actual[0])


if __name__ == "__main__":
    unittest.main()
