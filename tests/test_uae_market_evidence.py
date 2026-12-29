import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy.structural_dossiers_v3 import dossier, load, ROOT


class UAEMarketEvidenceTest(unittest.TestCase):
    def test_complete_comparative_rosters_no_dated_certification(self):
        tables = [t for t in market.load() if t["country"] == "AE"]
        self.assertEqual([t["season_start"] for t in tables], list(range(2021,2026)))
        for t in tables:
            self.assertTrue(t["historical_roster_matches_archive"])
            self.assertEqual((t["market_clubs"],t["sporting_clubs"]), (14,14))
            self.assertEqual(t["missing_clubs"] + t["extra_clubs"], [])
            self.assertIsNone(t["effective_date"])
            self.assertFalse(t["dated_relative_certified"])
        self.assertEqual(market.AE_ALIASES["Dibba Al-Fujairah Club"],"Dibba")
        self.assertEqual(market.AE_ALIASES["Dibba Al-Hisn SC"],"Dibba Al-Hisn")

    def test_dossiers_ready_but_not_automatically_classified(self):
        data = list(load())
        data[8] = {**data[8], "uae_ordinary_review": {}}
        data[6] = {**data[6], "uae_top_review": {}}
        for name in ("Ajman","Al Nasr","Al Jazira","Al Ain","Shabab Al Ahli","Bani Yas",
                     "Sharjah","Kalba","Al Wahda","Al Wasl","Khorfakkan"):
            d=dossier("AE",1,name,"2026/2027","2026-12-29",data)
            self.assertTrue(d["final_rank_market_review_ready"],name)
            self.assertEqual(d["comparable_season_market_years"],list(range(2021,2026)))
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])
        for name,years in (("Dubai United",[]),("Hatta",[2023]),("Al Dhafra",[2021,2022,2025])):
            d=dossier("AE",1,name,"2026/2027","2026-12-29",data)
            self.assertFalse(d["final_rank_market_review_ready"],name)
            self.assertEqual(d["comparable_season_market_years"],years)
        d=dossier("AE",1,"Al Ain","2026/2027","2026-12-29",data)
        self.assertEqual([r["rank_min"] for r in d["season_market_comparisons"]],[3,3,1,1,5])

    def test_missing_club_and_wrong_source_fail_closed(self):
        dataset=json.loads((ROOT/"docs/uae-transfermarkt-season-totals-2026-12-29.json").read_text())
        sporting=json.loads((ROOT/"experiments/academy/uae_d1_sporting_history.json").read_text())
        incomplete=copy.deepcopy(dataset)
        incomplete["observations"][0]["rows"].pop()
        table=market.compare(incomplete,sporting)[0]
        self.assertFalse(table["historical_roster_matches_archive"])
        self.assertTrue(all(r["rank_min"] is None for r in table["rows"]))
        invalid=copy.deepcopy(dataset)
        invalid["observations"][0]["source_url"]=invalid["observations"][1]["source_url"]
        with self.assertRaises(ValueError):
            market.compare(invalid,sporting)
