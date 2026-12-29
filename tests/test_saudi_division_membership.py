import copy
import unittest

from experiments.academy import division_transition_evidence as transitions
from experiments.academy.structural_dossiers_v3 import dossier, load


class SaudiMembershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()

    def d(self,club,cutoff="2026-12-29"):
        return dossier("SA",1,club,"2026/2027",cutoff,self.data)

    def test_ten_documented_paths_no_classification(self):
        expected={
            "Al Ahli":[(2021,1,15),(2022,2,1),(2023,1,3),(2024,1,5),(2025,1,3)],
            "Al Kholood":[(2021,2,8),(2022,2,7),(2023,2,3),(2024,1,9),(2025,1,14)],
            "Al Riyadh":[(2022,2,4),(2023,1,14),(2024,1,11),(2025,1,15)],
            "Al-Faisaly":[(2021,1,14),(2022,2,5),(2023,2,6),(2024,2,14),(2025,2,2)],
            "Neom SC":[(2024,2,1),(2025,1,8)],
            "Al Qadsiah":[(2021,2,7),(2022,2,11),(2023,2,1),(2024,1,4),(2025,1,4)],
            "Al Khaleej":[(2021,2,1),(2022,1,14),(2023,1,11),(2024,1,12),(2025,1,12)],
            "Al Diriyah":[(2021,2,17),(2025,2,3)],
            "Al Hazem":[(2021,1,16),(2022,2,2),(2023,1,18),(2024,2,3),(2025,1,9)],
            "Abha":[(2021,1,9),(2022,1,12),(2023,1,16),(2024,2,8),(2025,2,1)],
        }
        total=0
        for club,path in expected.items():
            d=self.d(club)
            self.assertEqual([(v["season_start"],v["division"],v["rank_in_archived_stage"]) for v in d["historical_division_path"]],path,club)
            self.assertFalse(d["final_rank_market_review_ready"],club)
            self.assertFalse(d["certified"],club)
            self.assertIsNone(d["ordinary_opponent_profile"],club)
            self.assertEqual(d["documented_other_division_years"],[y for y,division,_ in path if division==2])
            self.assertEqual(d["missing_market_years_explained_by_other_division"],d["documented_other_division_years"])
            total+=len(d["documented_other_division_years"])
            self.assertTrue(all(not v["administrative_cause_verified"] for v in d["division_transition_observations"]))
        self.assertEqual(total,20)
        self.assertEqual(self.d("Neom SC")["missing_market_years_unexplained"],[2021,2022,2023])
        self.assertEqual(self.d("Al Diriyah")["missing_market_years_unexplained"],[2022,2023,2024])
        self.assertEqual(self.d("Al Riyadh")["missing_market_years_unexplained"],[2021])

    def test_exact_five_d2_rosters_and_identity_correction(self):
        h=self.data[0]
        self.assertEqual([len(transitions._table(h,"SA",2,y,"2026-12-29")[0]) for y in range(2021,2026)],[20,18,18,18,18])
        self.assertIsNone(transitions._table(h,"SA",2,2024,"2026-12-28"))
        for fault in ("duplicate","correction","source","missing"):
            x=copy.deepcopy(h)
            t=next(t for _,_,t in x[("SA",2)] if t["season_start"]==2024)
            if fault=="duplicate":
                t["rows"][1]["club"]="NEOM SC"
            elif fault=="correction":
                t["rows"][0]["club"]="Al-Nojoom"
            elif fault=="source":
                t["identity_correction"]["official_source_url"]="https://example.com"
            else:
                t["rows"].pop()
            self.assertIsNone(transitions._table(x,"SA",2,2024,"2026-12-29"),fault)
        table=transitions._table(h,"SA",2,2024,"2026-12-29")
        self.assertIn("NEOM SC",table[0])
        self.assertNotIn("Al-Nojoom",table[0])
        self.assertEqual(transitions.membership_path(h,"SA",{"Al-Nojoom"},range(2021,2026),"2026-12-29"),[])

    def test_existing_six_classifications_unaffected(self):
        self.assertEqual(self.d("Al Hilal")["certified_level"],"TOP1")
        self.assertEqual(self.d("Al Nassr FC")["certified_level"],"TOP2")
        for club in ("Al-Fayha","Al-Taawoun","Al-Ettifaq","Al Fateh FC"):
            d=self.d(club)
            self.assertEqual(d["ordinary_opponent_profile"]["classification"],"HORS_TOP")
            self.assertEqual(d["division_transition_observations"],[])
            self.assertEqual(d["documented_other_division_years"],[])
