import json
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load, names, ROOT

class AsianAliasRecoveryTest(unittest.TestCase):
    def test_existing_sporting_rows_recovered_without_classifying(self):
        data=list(load())
        # Isolate the evidence under test: a separately reviewed AFC record
        # may certify these profiles, but the alias/market import alone cannot.
        data[6] = {**data[6], "saudi_afc_review": {}, "uae_top_review": {}}
        data[8] = {**data[8], "saudi_ordinary_review": {}, "saudi_remaining_review": {}, "uae_ordinary_review": {}}
        # Keep the older alias-only snapshot separate from the new 2021 split final.
        data[0] = {k:[r for r in v if r[0] != "china_2021_sporting_history.json"] for k,v in data[0].items()}
        archive=json.loads((ROOT/"docs/asia-club-alias-review-2026-12-29.json").read_text())
        self.assertEqual(len(archive["clubs"]),26)
        for r in archive["clubs"]:
            with self.subTest(club=r["club"]):
                d=dossier(r["country"],1,r["club"],"2026/2027","2026-12-29",data)
                self.assertEqual(d["seasons_with_single_rank_observation"],r["observed_seasons"])
                self.assertFalse(d["certified"])
                self.assertIsNone(d["ordinary_opponent_profile"])
                # Later independent market evidence may complete the profile; aliases alone never certify it.
                if d["missing_comparable_season_market_years"]:
                    self.assertFalse(d["final_rank_market_review_ready"])
        self.assertNotIn("Al-Nojoom",names("SA",1,"Neom SC"))
        self.assertNotIn("Shenzhen FC",names("CN",1,"Shenzhen Peng City"))
        self.assertNotIn("Al-Nasr",names("AE",1,"Al Nasr"))
