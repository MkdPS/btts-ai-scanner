import copy
import unittest

from experiments.academy.regional_d1_documentary import FILES, load_registry, summarize


class RegionalD1DocumentaryTests(unittest.TestCase):
    def test_all_ten_five_seasons(self):
        results = [summarize(load_registry(c)) for c in FILES]
        self.assertEqual(len(results), 10)
        for key, total in {"tables": 50, "club_seasons": 755, "official_tables": 5,
                           "secondary_tables": 45, "void_matches": 2, "excluded_clubs": 1,
                           "deductions": 13, "official_deductions": 2,
                           "strict_classifications": 0, "production_selections": 0}.items():
            self.assertEqual(sum(r[key] for r in results), total, key)

    def test_d1_scope_and_complete_seasons(self):
        for c in FILES:
            r = load_registry(c)
            expected = range(2022, 2027) if c == "NO" else range(2021, 2026)
            self.assertEqual([s["season_start"] for s in r["seasons"]], list(expected))
            self.assertTrue(all(s["division"] == 1 for s in r["seasons"]))

    def test_reject_d2_or_playoff(self):
        for field, value in (("division", 2), ("stage", "playoffs"), ("season_start", 2026)):
            r = load_registry("DZ")
            r["seasons"][0][field] = value
            with self.assertRaises(ValueError):
                summarize(r)

    def test_reject_missing_duplicate_or_unbalanced_rows(self):
        r = load_registry("SA")
        for mutation in ("missing", "duplicate", "goals"):
            bad = copy.deepcopy(r)
            rows = bad["seasons"][0]["rows"]
            if mutation == "missing":
                rows.pop()
            elif mutation == "duplicate":
                rows[1]["club"] = rows[0]["club"]
            else:
                rows[0]["goals_for"] += 1
            with self.assertRaises(ValueError):
                summarize(bad)

    def test_void_match_must_be_named_and_documented(self):
        for c, i in (("CY", 1), ("IL", 3)):
            r = load_registry(c)
            del r["seasons"][i]["void_match"]
            with self.assertRaises(ValueError):
                summarize(r)

    def test_royal_am_excluded(self):
        r = load_registry("ZA")
        s = r["seasons"][3]
        self.assertEqual(len(s["rows"]), 15)
        self.assertNotIn("Royal AM", [v["club"] for v in s["rows"]])
        del s["excluded_club"]
        with self.assertRaises(ValueError):
            summarize(r)

    def test_points_adjustments_have_provenance(self):
        r = load_registry("RO")
        row = next(v for v in r["seasons"][1]["rows"] if v["club"] == "AFC Hermannstadt (Sibiu)")
        self.assertEqual(row["points_adjustment"]["value"], -9)
        row["points_adjustment"]["source_url"] = r["seasons"][1]["source_url"]
        with self.assertRaises(ValueError):
            summarize(r)

    def test_no_production_or_strict_category(self):
        r = load_registry("DZ")
        r["strict_classifications"] = 1
        with self.assertRaises(ValueError):
            summarize(r)
        r = load_registry("DZ")
        r["seasons"][0]["rows"][0]["top"] = "TOP1"
        with self.assertRaises(ValueError):
            summarize(r)

    def test_source_names_preserved_and_distinct_clubs(self):
        ro = load_registry("RO")
        self.assertTrue(any(r.get("source_club") == "FC Dinamo București" and
                            r["club"] == "FC Dinamo 1948" for s in ro["seasons"] for r in s["rows"]))
        za = load_registry("ZA")
        clubs = {r["club"] for s in za["seasons"] for r in s["rows"]}
        self.assertTrue({"Moroka Swallows", "Marumo Gallants", "Siwelele FC", "SuperSport United"} <= clubs)


if __name__ == "__main__":
    unittest.main()
