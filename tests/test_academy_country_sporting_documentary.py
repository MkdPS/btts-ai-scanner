import copy
import unittest

from experiments.academy.country_sporting_documentary import load_registry, summarize


class CountrySportingDocumentaryTests(unittest.TestCase):
    def test_coverage_and_no_selection(self):
        for country, rows, official, corroborated, lower in (
            ("ES", 210, 10, 0, 10), ("IT", 200, 0, 7, 0), ("FR", 190, 0, 0, 0)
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
