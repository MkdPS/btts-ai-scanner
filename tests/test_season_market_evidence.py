import copy
import json
import unittest
from experiments.academy.season_market_evidence import compare, load, ROOT
from experiments.academy.structural_dossiers_v3 import dossier, load as load_dossiers


class SeasonMarketTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/"docs/belgium-transfermarkt-season-totals-2026-12-26.json").read_text())
        self.sporting=json.loads((ROOT/"experiments/academy/belgium_sporting_history.json").read_text())

    def test_all_five_belgian_rosters_reconciled(self):
        tables=load()
        self.assertEqual(len(tables),5)
        self.assertEqual(sum(r["market_clubs"] for r in tables),84)
        self.assertTrue(all(r["historical_roster_matches_archive"] for r in tables))
        self.assertTrue(all(r["effective_date"] is None and not r["dated_relative_certified"] for r in tables))

    def test_approved_level_preserved_not_certified(self):
        r=dossier("BE",1,"Anderlecht","2026/2027","2026-12-26",load_dossiers())
        self.assertEqual(r["user_approved_level"],"TOP3")
        self.assertEqual(r["comparable_season_market_years"],list(range(2021,2026)))
        self.assertEqual([x["rank_min"] for x in r["season_market_comparisons"]],[3,4,4,4,4])
        self.assertEqual(r["verified_relative_market_seasons"],[])
        self.assertFalse(r["certified"])

    def test_missing_club_disables_relative_rank(self):
        self.data["observations"][0]["rows"].pop()
        table=compare(self.data,self.sporting)[0]
        self.assertFalse(table["historical_roster_matches_archive"])
        self.assertTrue(table["missing_clubs"])
        self.assertTrue(all(r["rank_min"] is None for r in table["rows"]))

    def test_duplicate_and_wrong_season_and_false_date_rejected(self):
        for kind in ("duplicate","wrong_season","false_date"):
            test=copy.deepcopy(self.data)
            block=test["observations"][0]
            if kind=="duplicate":
                block["rows"].append(block["rows"][0])
            elif kind=="wrong_season":
                block["source_url"]=block["source_url"].replace("2021","2022")
            else:
                block["effective_date"]="2022-01-01"
            with self.assertRaises(ValueError):
                compare(test,self.sporting)

    def test_tied_values_have_rank_range(self):
        self.data["observations"][0]["rows"][1][1]=self.data["observations"][0]["rows"][0][1]
        rows=compare(self.data,self.sporting)[0]["rows"]
        self.assertEqual((rows[0]["rank_min"],rows[0]["rank_max"]),(1,2))
        self.assertEqual((rows[1]["rank_min"],rows[1]["rank_max"]),(1,2))

    def test_not_retroactive(self):
        r=dossier("BE",1,"Club Brugge","2026/2027","2026-12-25",load_dossiers())
        self.assertEqual(r["season_market_comparisons"],[])
        self.assertEqual(r["comparable_season_market_years"],[])

    def test_cross_division_does_not_inherit_market(self):
        r=dossier("BE",2,"Club Brugge","2026/2027","2026-12-26",load_dossiers())
        self.assertEqual(r["season_market_comparisons"],[])
