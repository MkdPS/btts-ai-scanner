import copy
import json
import unittest
from experiments.academy.season_market_evidence import compare, load, ROOT
from experiments.academy.structural_dossiers_v3 import dossier, load as load_dossiers


class SeasonMarketTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/"docs/belgium-transfermarkt-season-totals-2026-12-26.json").read_text())
        self.sporting=json.loads((ROOT/"experiments/academy/belgium_sporting_history.json").read_text())


    def test_spain_five_complete_seasons(self):
        tables = [t for t in load() if (t["country"],t["division"]) == ("ES",1)]
        self.assertEqual([t["season_start"] for t in tables], list(range(2021, 2026)))
        self.assertEqual([t["market_clubs"] for t in tables], [20] * 5)
        self.assertTrue(all(t["historical_roster_matches_archive"] for t in tables))
        self.assertTrue(all(t["effective_date"] is None and not t["dated_relative_certified"] for t in tables))
        self.assertTrue(all(t["source_access"] == "indexed_full_season_table" for t in tables))
        ds = load_dossiers()
        for name in ("Osasuna", "Real Betis", "Rayo Vallecano", "Real Sociedad",
                     "Barcelona", "Atlético Madrid", "Valencia", "Getafe",
                     "Athletic Club", "Real Madrid", "Villarreal", "Sevilla", "Celta Vigo"):
            d = dossier("ES", 1, name, "2026/2027", "2026-12-28", ds)
            self.assertEqual(d["comparable_season_market_years"], list(range(2021, 2026)), name)
            self.assertTrue(d["final_rank_market_review_ready"], name)
            self.assertEqual(d["certified"], name in ("Barcelona", "Atlético Madrid", "Real Madrid", "Real Betis", "Real Sociedad", "Athletic Club", "Villarreal"), name)
        d = dossier("ES", 1, "Real Madrid", "2026/2027", "2026-12-28", ds)
        self.assertEqual([r["rank_min"] for r in d["season_market_comparisons"]], [1] * 5)
        self.assertEqual(dossier("ES", 1, "Real Madrid", "2026/2027", "2026-12-27", ds)["comparable_season_market_years"], [])
        self.assertEqual(dossier("ES", 2, "Real Madrid", "2026/2027", "2026-12-28", ds)["comparable_season_market_years"], [])
        self.assertFalse(dossier("ES", 1, "Levante", "2026/2027", "2026-12-28", ds)["final_rank_market_review_ready"])

    def test_spain_requires_complete_round_robin_and_roster(self):
        archive = json.loads((ROOT / "docs/spain-transfermarkt-season-totals-2026-12-28.json").read_text())
        sporting = json.loads((ROOT / "experiments/academy/spain_sporting_history.json").read_text())
        next(t for t in sporting["seasons"] if t["division"] == 1 and t["season_start"] == 2021)["rows"][0]["played"] = 37
        self.assertFalse(compare(archive, sporting)[0]["historical_roster_matches_archive"])


    def test_germany_five_complete_seasons(self):
        tables = [t for t in load() if (t["country"],t["division"]) == ("DE",1)]
        self.assertEqual([t["season_start"] for t in tables], list(range(2021, 2026)))
        self.assertEqual([t["market_clubs"] for t in tables], [18] * 5)
        self.assertTrue(all(t["historical_roster_matches_archive"] for t in tables))
        self.assertTrue(all(t["effective_date"] is None and not t["dated_relative_certified"] for t in tables))
        ds = load_dossiers()
        for name in ("Eintracht Frankfurt", "VfB Stuttgart", "RB Leipzig", "Augsburg",
                     "Union Berlin", "Bayern München", "Borussia Mönchengladbach",
                     "Bayer Leverkusen", "Borussia Dortmund", "Mainz 05", "Hoffenheim", "Freiburg"):
            d = dossier("DE", 1, name, "2026/2027", "2026-12-28", ds)
            self.assertEqual(d["comparable_season_market_years"], list(range(2021, 2026)), name)
            self.assertTrue(d["final_rank_market_review_ready"], name)
            self.assertEqual(d["certified"], name in ("RB Leipzig", "Bayern München", "Borussia Dortmund", "Bayer Leverkusen", "Eintracht Frankfurt"), name)
        d = dossier("DE", 1, "Bayern München", "2026/2027", "2026-12-28", ds)
        self.assertEqual([r["rank_min"] for r in d["season_market_comparisons"]], [1] * 5)
        self.assertEqual(dossier("DE", 1, "Bayern München", "2026/2027", "2026-12-27", ds)["comparable_season_market_years"], [])
        self.assertFalse(dossier("DE", 1, "Werder Bremen", "2026/2027", "2026-12-28", ds)["final_rank_market_review_ready"])

    def test_germany_rejects_nonfinal_round_robin(self):
        archive = json.loads((ROOT / "docs/germany-transfermarkt-season-totals-2026-12-28.json").read_text())
        sporting = json.loads((ROOT / "experiments/academy/germany_sporting_history.json").read_text())
        next(t for t in sporting["seasons"] if t["division"] == 1 and t["season_start"] == 2021)["rows"][0]["played"] = 33
        self.assertFalse(compare(archive, sporting)[0]["historical_roster_matches_archive"])

    def test_france_five_seasons_rosters_and_final_ranks(self):
        tables=[t for t in load() if (t["country"],t["division"])==("FR",1)]
        self.assertEqual([t["market_clubs"] for t in tables],[20,20,18,18,18])
        self.assertTrue(all(t["historical_roster_matches_archive"] for t in tables))
        self.assertTrue(all(t["effective_date"] is None for t in tables))
        data=load_dossiers()
        for club,rank,market in (("Monaco",[3,6,2,3,7],[3,3,2,2,4]),("Nice",[5,9,5,4,16],[7,6,7,8,9])):
            d=dossier("FR",1,club,"2026/2027","2026-12-27",data)
            self.assertEqual([x["rank"] for x in d["secondary_final_observations"]],rank)
            self.assertEqual([x["rank_min"] for x in d["season_market_comparisons"]],market)
            self.assertTrue(d["final_rank_market_review_ready"])
            self.assertFalse(d["certified"])
        d=dossier("FR",1,"Toulouse","2026/2027","2026-12-27",data)
        self.assertEqual(d["comparable_season_market_years"],[2022,2023,2024,2025])
        self.assertFalse(d["final_rank_market_review_ready"])

    def test_all_five_belgian_rosters_reconciled(self):
        tables=[t for t in load() if t["country"]=="BE"]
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

    def test_portugal_five_season_tables_and_mixed_dated_roster(self):
        tables=[t for t in load() if t["country"]=="PT"]
        seasonal=[t for t in tables if t["effective_date"] is None]
        self.assertEqual([t["season_start"] for t in seasonal],[2021,2022,2023,2024,2025])
        self.assertEqual(sum(t["market_clubs"] for t in seasonal),90)
        self.assertTrue(all(t["historical_roster_matches_archive"] for t in seasonal))
        dated=[t for t in tables if t["effective_date"]]
        self.assertEqual(len(dated),2)
        for t in dated:
            self.assertFalse(t["historical_roster_matches_archive"])
            self.assertTrue(all(r["rank_min"] is None for r in t["rows"]))
        direct=next(t for t in dated if t["effective_date"]=="2023-01-01")
        self.assertIn("FC Alverca",direct["raw_extra_clubs"])
        self.assertEqual(direct["missing_clubs"],["Boavista FC","FC Paços de Ferreira"])
        self.assertEqual(direct["market_clubs"],16)
        self.assertIn("Boavista FC",direct["missing_clubs"])
        d=dossier("PT",1,"Benfica","2026/2027","2026-12-26",load_dossiers())
        self.assertEqual(d["comparable_season_market_years"],[2021,2022,2023,2024,2025])
        self.assertEqual(d["comparable_dated_market_years"],[])
        self.assertFalse(d["certified"])

    def test_swiss_dated_comparison_not_certified(self):
        tables=[t for t in load() if t["country"]=="CH"]
        self.assertEqual(len(tables),6)
        self.assertTrue(all(t["historical_roster_matches_archive"] for t in tables if not t["effective_date"]))
        dated=next(t for t in tables if t["effective_date"])
        self.assertEqual(dated["effective_date"],"2025-11-15")
        self.assertTrue(dated["historical_roster_matches_archive"])
        self.assertEqual(dated["raw_missing_clubs"],["FC Winterthur"])
        self.assertEqual(dated["raw_extra_clubs"],["FC Vaduz"])
        self.assertEqual(dated["missing_clubs"],[])
        self.assertEqual(dated["extra_clubs"],[])
        self.assertTrue(dated["prior_source_roster_conflict"])
        self.assertTrue(dated["reconstructed_from_supplements"])
        winterthur=next(r for r in dated["rows"] if r["club"]=="FC Winterthur")
        self.assertEqual(winterthur["eur_m"],9.95)
        self.assertEqual(winterthur["rank_min"],12)
        self.assertIn("/C2/",winterthur["row_source_url"])
        self.assertFalse(dated["dated_relative_certified"])
        self.assertEqual(sum(t["market_clubs"] for t in tables if t["effective_date"] is None),56)
        d=dossier("CH",1,"Basel","2026/2027","2026-12-26",load_dossiers())
        self.assertEqual(d["comparable_dated_market_years"],[2025])
        evidence=next(r for r in d["season_market_comparisons"] if r["effective_date"])
        self.assertTrue(evidence["prior_source_roster_conflict"])
        self.assertEqual(evidence["raw_missing_clubs"],["FC Winterthur"])
        self.assertEqual(evidence["missing_historical_clubs"],[])
        self.assertEqual(d["comparable_season_market_years"],list(range(2021,2026)))
        self.assertEqual(d["verified_relative_market_seasons"],[])
        self.assertEqual(d["user_approved_level"],"TOP2")
        self.assertFalse(d["certified"])

    def test_dated_source_wrong_cutoff_and_outside_season(self):
        data=json.loads((ROOT/"docs/switzerland-transfermarkt-season-totals-2026-12-26.json").read_text())
        sporting=json.loads((ROOT/"experiments/academy/switzerland_sporting_history.json").read_text())
        for new_date in ("2025-10-15","2024-11-15"):
            broken=copy.deepcopy(data)
            block=next(b for b in broken["observations"] if b["effective_date"])
            block["effective_date"]=new_date
            if new_date.startswith("2024"):
                block["source_url"]=block["source_url"].replace("2025-11-15",new_date)
            with self.assertRaises(ValueError):
                compare(broken,sporting)

    def test_direct_browser_season_urls_and_market_ranks(self):
        from experiments.academy.season_market_evidence import source_matches
        url="https://www.transfermarkt.fr/super-league/startseite/wettbewerb/C1/plus/?saison_id=2021"
        self.assertTrue(source_matches(url,"C1",2021))
        self.assertFalse(source_matches(url,"C1",2022))
        self.assertFalse(source_matches(url+"&saison_id=2022","C1",2021))
        self.assertFalse(source_matches("https://www.transfermarkt.fr/super-league/startseite/wettbewerb/C1/saison_id/2021?saison_id=2022","C1",2021))
        data=load_dossiers()
        for country,club,year,value,rank in (("CH","Young Boys",2021,74.97,1),
                ("CH","Basel",2023,92.50,1),("PT","Benfica",2022,477.58,1)):
            d=dossier(country,1,club,"2026/2027","2026-12-26",data)
            row=next(r for r in d["season_market_comparisons"] if r["season_start"]==year and r["effective_date"] is None)
            self.assertEqual((row["eur_m"],row["rank_min"]),(value,rank))
            self.assertEqual(row["source_access"],"direct_browser_visible_season_table")
            self.assertFalse(row["dated_relative_certified"])
            self.assertFalse(d["certified"])

    def test_supplements_reject_unmatched_date_league_duplicate_and_unverified_source(self):
        data=json.loads((ROOT/"docs/switzerland-transfermarkt-season-totals-2026-12-26.json").read_text())
        sporting=json.loads((ROOT/"experiments/academy/switzerland_sporting_history.json").read_text())
        for field,value in (("effective_date","2025-12-01"),("league_at_date","Challenge League"),
                ("club","FC Basel 1893"),("club","FC Vaduz"),("source_url","https://example.com/"),
                ("source_access","indexed_search_excerpt_direct_not_verified")):
            broken=copy.deepcopy(data)
            row=next(b for b in broken["observations"] if b["effective_date"])["supplemental_rows"][0]
            row[field]=value
            with self.assertRaises(ValueError):
                compare(broken,sporting)

    def test_england_five_complete_seasons(self):
        tables=[t for t in load() if (t["country"],t["division"])==("EN",1)]
        self.assertEqual([t["season_start"] for t in tables],list(range(2021,2026)))
        self.assertEqual(sum(t["market_clubs"] for t in tables),100)
        self.assertTrue(all(t["historical_roster_matches_archive"] and t["effective_date"] is None for t in tables))
        ds=load_dossiers()
        for name,expected in (("Manchester City",[1,1,1,1,1]),("Manchester United",[4,4,6,5,6]),("Arsenal",[6,2,2,3,2])):
            d=dossier("EN",1,name,"2026/2027","2026-12-27",ds)
            self.assertEqual(d["comparable_season_market_years"],list(range(2021,2026)))
            self.assertEqual([v["rank_min"] for v in d["season_market_comparisons"]],expected)
            self.assertTrue(d["certified"])
        self.assertEqual(dossier("EN",1,"Arsenal","2026/2027","2026-12-26",ds)["comparable_season_market_years"],[])

