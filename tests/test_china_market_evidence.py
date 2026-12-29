import copy
import json
import unittest

from experiments.academy import season_market_evidence as market
from experiments.academy import official_final_evidence as finals
from experiments.academy.structural_dossiers_v3 import ROOT, dossier, load


class ChinaCalendarMarketEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.data = list(load())
        self.data[6] = {**self.data[6], "china_continental_review": {}}
        self.data[8] = {**self.data[8], "china_continental_review": {}}
        self.market = json.loads((ROOT/"docs/china-transfermarkt-season-totals-2026-12-29.json").read_text())
        self.sporting = json.loads((ROOT/"experiments/academy/china_d1_sporting_history.json").read_text())
        split = json.loads((ROOT/"experiments/academy/china_2021_sporting_history.json").read_text())
        self.sporting["seasons"] += split["seasons"]

    def test_exact_five_calendar_rosters(self):
        blocks = market.compare(self.market, self.sporting)
        self.assertEqual([b["market_clubs"] for b in blocks], [16,18,16,16,16])
        self.assertTrue(all(b["historical_roster_matches_archive"] and not b["dated_relative_certified"] for b in blocks))
        for club in ["Shanghai Port","Shanghai Shenhua","Shandong Taishan","Beijing Guoan","Tianjin Jinmen Tiger","Henan"]:
            d = dossier("CN",1,club,"2026/2027","2026-12-29",self.data)
            self.assertTrue(d["final_rank_market_review_ready"],club)
            self.assertEqual(d["secondary_final_years"],list(range(2021,2026)))
            self.assertEqual(d["comparable_season_market_years"],list(range(2021,2026)))
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])

    def test_no_conflation_or_backdating(self):
        for club, years in [("Wuhan Three Towns",[2022,2023,2024,2025]),("Qingdao Hainiu",[2023,2024,2025]),
                ("Shenzhen Peng City",[2024,2025]),("Dalian Yingbo",[2025])]:
            d = dossier("CN",1,club,"2026/2027","2026-12-29",self.data)
            self.assertEqual(d["comparable_season_market_years"],years)
            self.assertFalse(d["final_rank_market_review_ready"])
        old = dossier("CN",1,"Shanghai Port","2026/2027","2026-12-28",self.data)
        self.assertEqual(old["secondary_final_years"],[2022,2023,2024,2025])
        self.assertEqual(old["comparable_season_market_years"],[])
        d = dossier("CN",1,"Shanghai Shenhua","2026/2027","2026-12-29",self.data)
        self.assertEqual(d["secondary_final_observations"][0]["rank"],9)
        self.assertEqual(d["secondary_final_recurrence"]["top_four"],2)

    def test_selector_offset_and_incomplete_roster(self):
        for bad in ("year", "heading"):
            a = copy.deepcopy(self.market)
            if bad == "year":
                a["observations"][0]["source_url"]=a["observations"][0]["source_url"].replace("/2020","/2021")
            else:
                a["observations"][0]["displayed_season"]=2020
            with self.assertRaises(ValueError):
                market.compare(a,self.sporting)
        a = copy.deepcopy(self.market)
        a["observations"][0]["rows"].pop()
        b = market.compare(a,self.sporting)[0]
        self.assertFalse(b["historical_roster_matches_archive"])
        self.assertTrue(all(r["rank_min"] is None for r in b["rows"]))

    def test_split_final_wrong_group_rejected(self):
        history = copy.deepcopy(self.data[0][("CN",1)])
        table = next(t for _,_,t in history if t["season_start"]==2021)
        table["rows"][8]["final_group"]="championship"
        calculated = finals.secondary_for_club(self.data[5],"CN",1,{"Shanghai Shenhua"},2026,"2026-12-29",history)
        self.assertEqual([r["season"] for r in calculated],[2022,2023,2024,2025])


if __name__ == "__main__":
    unittest.main()
