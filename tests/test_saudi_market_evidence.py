import unittest
from experiments.academy import season_market_evidence
from experiments.academy.structural_dossiers_v3 import dossier, load

class SaudiMarketEvidenceTest(unittest.TestCase):
    def test_complete_comparisons_and_no_unapproved_classification(self):
        tables=[t for t in season_market_evidence.load() if t["country"]=="SA"]
        self.assertEqual(len(tables),5)
        self.assertEqual(sum(t["market_clubs"] for t in tables),86)
        self.assertTrue(all(t["historical_roster_matches_archive"] and t["effective_date"] is None for t in tables))
        data=list(load())
        # Isolate the evidence under test: a separately reviewed AFC record
        # may certify these profiles, but the alias/market import alone cannot.
        data[6] = {**data[6], "saudi_afc_review": {}}
        data[8] = {**data[8], "saudi_ordinary_review": {}, "saudi_remaining_review": {}}
        for name in ("Al Hilal","Al Nassr FC","Al Ittihad","Al Shabab","Al-Taawoun","Al-Fayha","Al-Ettifaq","Al Fateh FC"):
            d=dossier("SA",1,name,"2026/2027","2026-12-29",data)
            self.assertTrue(d["final_rank_market_review_ready"],name)
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])
        d=dossier("SA",1,"Neom SC","2026/2027","2026-12-29",data)
        self.assertEqual([(r["season"],r["rank"]) for r in d["secondary_final_observations"]],[(2025,8)])
        self.assertEqual(d["comparable_season_market_years"],[2025])
        self.assertFalse(d["certified"])
        self.assertEqual(dossier("SA",1,"Neom SC","2026/2027","2026-12-28",data)["secondary_final_observations"],[])
