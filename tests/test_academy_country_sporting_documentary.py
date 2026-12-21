import copy
import unittest

from experiments.academy.country_sporting_documentary import load_registry, summarize


class CountrySportingDocumentaryTests(unittest.TestCase):
    def test_coverage_and_no_selection(self):
        for country, rows, official, corroborated, lower in (
            ("ES", 210, 10, 0, 10), ("IT", 200, 0, 7, 0), ("FR", 190, 0, 0, 0),
            ("PT", 180, 3, 7, 0), ("BE", 152, 2, 0, 0), ("NL", 190, 0, 0, 0),
            ("AT", 139, 4, 1, 0), ("CH", 106, 0, 0, 0), ("SC", 110, 1, 0, 0),
            ("DK", 120, 10, 0, 0), ("TR", 192, 10, 0, 0), ("GR", 198, 0, 0, 0), ("EN", 220, 4, 0, 0)
        ):
            with self.subTest(country=country):
                out = summarize(load_registry(country))
                self.assertEqual((out["tables"],out["club_seasons"],out["official_full_tables"],
                                  out["official_rank_points_corroborated"],out["lower_seasons"]),
                                 (15 if country == "GR" else 10, rows, official, corroborated, lower))
                self.assertEqual(out["strict_classifications"], 0)
                self.assertEqual(out["production_selections"], 0)

    def test_england_regular_seasons_and_postseason_correction(self):
        reg = load_registry("EN")
        tables = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual(summarize(reg)["complete_top_two_histories"], 35)
        self.assertEqual(summarize(reg)["point_adjustments"], 10)
        wigan = tables[(2022, 2)]["rows"][-1]
        self.assertEqual((wigan["club"], wigan["points"], wigan["points_adjustment"]["value"]),
                         ("Wigan Athletic", 39, -6))
        wigan["points"], wigan["points_adjustment"]["value"] = 42, -3
        with self.assertRaises(ValueError):
            summarize(reg)
        reg = load_registry("EN")
        reg["seasons"][0]["stage"] = "playoffs"
        with self.assertRaises(ValueError):
            summarize(reg)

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


    def test_denmark_both_divisions_presplit_official(self):
        reg = load_registry("DK")
        out = summarize(reg)
        self.assertEqual((out["clubs"], out["complete_top_two_histories"]), (31, 18))
        self.assertTrue(all(s["stage"] == "regular_stage" and len(s["rows"]) == 12
                            and all(r["played"] == 22 for r in s["rows"]) for s in reg["seasons"]))
        tab = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        self.assertEqual(tab[(2025,1)]["rows"][6]["club"], "F.C. København")
        self.assertEqual(tab[(2021,2)]["rows"][0]["club"], "FC Helsingør")
        tab[(2021,2)]["stage"] = "regular_season"
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_turkey_official_negative_points_and_double_forfeit(self):
        reg = load_registry("TR")
        out = summarize(reg)
        self.assertEqual((out["clubs"], out["complete_top_two_histories"], out["point_adjustments"],
                          out["unconfirmed_adjustment_causes"]), (50, 27, 13, 13))
        tab = {(s["season_start"], s["division"]): s for s in reg["seasons"]}
        d1 = {r["club"]: r for r in tab[(2022,1)]["rows"]}
        self.assertEqual(d1["Kayserispor"]["points"], 47)
        d2 = {r["club"]: r for r in tab[(2022,2)]["rows"]}
        self.assertEqual(d2["Adanaspor"]["rank"], 17)
        self.assertEqual(tab[(2024,2)]["rows"][-1]["points"], -21)
        self.assertEqual(tab[(2025,2)]["rows"][-1]["points"], -57)
        self.assertNotIn("Yeni Malatyaspor", [r["club"] for r in tab[(2023,2)]["rows"]])
        self.assertEqual(reg["withdrawals"][0]["club"], "Yeni Malatyaspor")
        del tab[(2022,2)]["double_forfeit"]
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_turkey_double_forfeit_does_not_allow_arbitrary_imbalance(self):
        reg = load_registry("TR")
        t = next(s for s in reg["seasons"] if (s["season_start"], s["division"]) == (2022,2))
        t["rows"][0]["goals_for"] += 1
        with self.assertRaises(ValueError):
            summarize(reg)
        reg = load_registry("TR")
        t = next(s for s in reg["seasons"] if (s["season_start"], s["division"]) == (2024,2))
        del t["rows"][-1]["points_adjustment"]
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_greece_separate_groups_and_secondary_only(self):
        reg = load_registry("GR")
        out = summarize(reg)
        self.assertEqual((out["tables"], out["reserve_teams"], out["unconfirmed_adjustment_causes"]),
                         (15, 5, 12))
        t = {(s["season_start"], s["division"], s.get("group")): s for s in reg["seasons"]}
        self.assertEqual(len(t[(2021,2,"North")]["rows"]), 17)
        self.assertEqual(len(t[(2023,2,"South")]["rows"]), 12)
        self.assertEqual(t[(2022,2,"South")]["rows"][-1]["points"], -11)
        self.assertEqual(t[(2025,2,"North")]["rows"][0]["rank"], 1)
        self.assertEqual(t[(2025,2,"South")]["rows"][0]["rank"], 1)
        t[(2025,2,"South")]["group"] = "North"
        with self.assertRaises(ValueError):
            summarize(reg)

    def test_greece_missing_group_and_duplicate_identity_rejected(self):
        reg = load_registry("GR")
        reg["seasons"].pop()
        with self.assertRaises(ValueError):
            summarize(reg)
        reg = load_registry("GR")
        t = {(s["season_start"], s["division"], s.get("group")): s for s in reg["seasons"]}
        t[(2021,2,"South")]["rows"][0]["club"] = t[(2021,2,"North")]["rows"][0]["club"]
        with self.assertRaises(ValueError):
            summarize(reg)
