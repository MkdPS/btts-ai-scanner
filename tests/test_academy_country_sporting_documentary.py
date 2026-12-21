import copy
import unittest

from experiments.academy.country_sporting_documentary import load_registry, summarize


class CountrySportingDocumentaryTests(unittest.TestCase):
    def test_coverage_and_no_selection(self):
        for country, rows, official, corroborated, lower in (
            ("ES", 210, 10, 0, 10), ("IT", 200, 0, 7, 0), ("FR", 190, 0, 0, 0),
            ("PT", 180, 3, 7, 0), ("BE", 152, 2, 0, 0), ("NL", 190, 0, 0, 0),
            ("AT", 139, 4, 1, 0), ("CH", 106, 0, 0, 0), ("SC", 110, 1, 0, 0)
        ):
            with self.subTest(country=country):
                out = summarize(load_registry(country))
                self.assertEqual((out["tables"],out["club_seasons"],out["official_full_tables"],
                                  out["official_rank_points_corroborated"],out["lower_seasons"]),
                                 (10, rows, official, corroborated, lower))
                self.assertEqual(out["strict_classifications"], 0)
                self.assertEqual(out["production_selections"], 0)

    def test_spain_final_round_and_reserve(self):
        reg = load_registry("ES")
        table = next(s for s in reg["seasons"] if (s["season_start"], s["division"]) == (2022,2))
        ranks = {r["club"]: (r["rank"],r["points"],r["played"]) for r in table["rows"]}
        self.assertEqual(ranks["Real Racing Club de Santander"], (12,54,42))
        self.assertEqual(ranks["SD Ponferradina"], (19,44,42))
        self.assertEqual(ranks["Granada CF"], (1,75,42))
        self.assertEqual(len(reg["reserve_teams"]), 2)

    def test_italy_corrected_rank(self):
        reg = load_registry("IT")
        table = next(s for s in reg["seasons"] if (s["season_start"], s["division"]) == (2024,2))
        row = next(r for r in table["rows"] if r["club"] == "Brescia")
        self.assertEqual((row["rank"],row["points"],row["points_adjustment"]["value"]), (18,39,-4))
        self.assertEqual(table["official_rank_source"]["document_date"], "2025-06-11")

    def test_incomplete_or_duplicate_table_rejected(self):
        reg = load_registry("ES")
        reg["seasons"][0]["rows"].pop()
        with self.assertRaises(ValueError):
            summarize(reg)
        reg = load_registry("ES")
        reg["seasons"].append(copy.deepcopy(reg["seasons"][0]))
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_unexplained_points_adjustment_rejected(self):
        reg = load_registry("FR")
        r = reg["seasons"][0]["rows"][0]
        r["points"] -= 1
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_secondary_cannot_be_promoted_to_official(self):
        reg = load_registry("FR")
        reg["seasons"][0]["source_type"] = "official_final_table"
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_lower_tier_not_d1_and_qualitative_inference_rejected(self):
        reg = load_registry("ES")
        reg["lower_seasons"][0]["division"] = 1
        with self.assertRaises(ValueError):
            summarize(reg)
        reg = load_registry("IT")
        reg["seasons"][0]["rows"][0]["structural_level"] = "TOP1"
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_imbalance_rejected(self):
        reg = load_registry("ES")
        reg["seasons"][0]["rows"][0]["goals_for"] += 1
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_portugal_rank_and_separate_historical_identity(self):
        reg = load_registry("PT")
        tab = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual(tab[(2024,1)]["rows"][10]["club"], "Rio Ave FC")
        self.assertEqual(tab[(2024,1)]["rows"][15]["club"], "AVS Futebol SAD")
        self.assertEqual(tab[(2021,2)]["rows"][11]["club"], "UD Vilafranquense")
        self.assertEqual(tab[(2022,2)]["rows"][15]["club"], "BSAD")
        self.assertEqual(tab[(2023,2)]["rows"][17]["club"], "CF Os Belenenses")
        self.assertEqual(tab[(2021,1)]["official_rank_source"]["date_status"], "undated_dynamic_archive")
        self.assertEqual(tab[(2022,2)]["rows"][14]["points_adjustment"]["source_type"], "official")

    def test_belgian_phases_and_withdrawal(self):
        reg = load_registry("BE")
        tab = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual(tab[(2021,2)]["rows"][0]["played"], 28)
        self.assertEqual(tab[(2022,2)]["rows"][0]["played"], 22)
        self.assertEqual(tab[(2022,2)]["stage"], "regular_stage")
        self.assertEqual(tab[(2024,2)]["rows"][0]["played"], 28)
        self.assertEqual(len(tab[(2024,2)]["rows"]), 15)
        self.assertNotIn("Deinze", [r["club"] for r in tab[(2024,2)]["rows"]])
        self.assertEqual(reg["withdrawals"][0]["club"], "Deinze")
        tab[(2022,2)]["stage"] = "regular_season"
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_dutch_reserves_and_finance_not_budget(self):
        reg = load_registry("NL")
        self.assertEqual(len(reg["reserve_teams"]), 4)
        self.assertEqual(summarize(reg)["complete_top_two_histories"], 38)
        self.assertEqual(reg["finance"][0]["metric"], "net_turnover")
        self.assertEqual(len(reg["finance"][0]["seasons"]), 5)
        tab = next(s for s in reg["seasons"] if (s["season_start"], s["division"]) == (2025,2))
        row = next(r for r in tab["rows"] if r["club"] == "Vitesse")
        self.assertEqual(row["points_adjustment"]["value"], -12)
        self.assertEqual(row["points_adjustment"]["source_type"], "official")

    def test_austria_administrative_ranks_and_licensing(self):
        reg = load_registry("AT")
        t = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual(t[(2021,2)]["rows"][-1]["club"], "FC Wacker Innsbruck")
        self.assertEqual(t[(2021,2)]["rows"][-1]["points"], 40)
        self.assertEqual(t[(2023,2)]["rows"][-2]["club"], "DSV Leoben")
        self.assertEqual(t[(2024,2)]["rows"][7]["points"], 41)
        self.assertEqual(t[(2024,2)]["rows"][8]["club"], "Floridsdorfer AC")
        self.assertEqual(t[(2024,2)]["rows"][8]["points"], 39)
        self.assertEqual(t[(2025,2)]["rows"][-1]["club"], "SK Austria Klagenfurt")
        self.assertEqual(t[(2025,2)]["rows"][-2]["points"], 16)
        self.assertEqual(reg["withdrawals"][0]["club"], "SV Stripfing/Weiden")
        self.assertEqual(len(t[(2025,2)]["rows"]), 15)
        t[(2025,2)]["administrative_tail"] = []
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_swiss_format_and_superseded_points_deduction(self):
        reg = load_registry("CH")
        t = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual((len(t[(2022,1)]["rows"]), t[(2022,1)]["rows"][0]["played"]), (10,36))
        self.assertEqual((len(t[(2023,1)]["rows"]), t[(2023,1)]["rows"][0]["played"]), (12,33))
        self.assertEqual(t[(2023,1)]["stage"], "regular_stage")
        rows = {r["club"]: r for r in t[(2024,2)]["rows"]}
        self.assertEqual(rows["AC Bellinzona"]["points"], 44)
        self.assertNotIn("points_adjustment", rows["AC Bellinzona"])
        self.assertEqual(rows["FC Schaffhausen"]["points_adjustment"]["value"], -3)

    def test_scotland_native_financial_currency_and_presplit(self):
        reg = load_registry("SC")
        t = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual(t[(2025,1)]["rows"][0]["club"], "Heart of Midlothian")
        self.assertEqual(t[(2025,1)]["rows"][0]["played"], 33)
        self.assertEqual(t[(2025,2)]["source_type"], "official_final_table")
        self.assertEqual(reg["finance"][0]["currency"], "GBP")
        self.assertEqual(reg["finance"][0]["seasons"][-1]["amount_gbp"], 111032000)
        reg["finance"][0]["currency"] = "EUR"
        with self.assertRaises(ValueError):
            summarize(reg)
