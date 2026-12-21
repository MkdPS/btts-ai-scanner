import copy
import unittest

from experiments.academy.calendar_d1_documentary import FILES, load_registry, summarize


class CalendarD1DocumentaryTests(unittest.TestCase):
    def test_complete_scopes(self):
        expected = {"CN": (82, 0, 12), "JP": (96, 5, 0), "BR": (100, 5, 0), "AR": (144, 0, 0)}
        for c in FILES:
            with self.subTest(country=c):
                summary = summarize(load_registry(c))
                self.assertEqual((summary["club_seasons"], summary["official_tables"], summary["deductions"]), expected[c])
                self.assertEqual(summary["tables"], 5)
                self.assertEqual(summary["strict_classifications"], 0)
                self.assertEqual(summary["production_selections"], 0)

    def test_reject_incomplete_or_wrong_division(self):
        for c in FILES:
            for field, value in (("division", 2), ("stage", "cup"), ("source_type", "unknown")):
                data = load_registry(c)
                data["seasons"][0][field] = value
                with self.assertRaises(ValueError):
                    summarize(data)
            data = load_registry(c)
            data["seasons"].pop()
            with self.assertRaises(ValueError):
                summarize(data)

    def test_reject_special_japan_tournament(self):
        data = load_registry("JP")
        data["seasons"][-1]["season_start"] = 2026
        with self.assertRaises(ValueError):
            summarize(data)

    def test_reject_argentina_mixed_cup_table(self):
        data = load_registry("AR")
        data["seasons"][0]["stage"] = "annual_regular_group_stages"
        with self.assertRaises(ValueError):
            summarize(data)

    def test_reject_duplicate_and_unbalanced_goals(self):
        original = load_registry("BR")
        data = copy.deepcopy(original)
        data["seasons"][0]["rows"][1]["club"] = data["seasons"][0]["rows"][0]["club"]
        with self.assertRaises(ValueError):
            summarize(data)
        data = copy.deepcopy(original)
        data["seasons"][0]["rows"][0]["goals_for"] += 1
        with self.assertRaises(ValueError):
            summarize(data)

    def test_reject_missing_or_fabricated_deduction(self):
        data = load_registry("CN")
        row = next(r for r in data["seasons"][-1]["rows"] if r["club"] == "Shanghai Shenhua")
        del row["points_adjustment"]
        with self.assertRaises(ValueError):
            summarize(data)
        data = load_registry("CN")
        row = data["seasons"][-1]["rows"][0]
        row["points"] -= 1
        with self.assertRaises(ValueError):
            summarize(data)

    def test_reject_invented_top_classification(self):
        data = load_registry("AR")
        data["seasons"][0]["rows"][0]["top"] = 1
        with self.assertRaises(ValueError):
            summarize(data)

    def test_collision_prone_names_remain_distinct(self):
        for country, pairs in {
            "CN": [("Dalian Pro", "Dalian Yingbo"), ("Shenzhen FC", "Shenzhen Peng City"),
                   ("Wuhan Three Towns", "Wuhan Yangtze River")],
            "AR": [("Gimnasia La Plata", "Gimnasia Mendoza"),
                   ("Estudiantes La Plata", "Estudiantes Río Cuarto"),
                   ("Independiente", "Independiente Rivadavia")],
            "BR": [("Atlético Mineiro", "Atlético Goianiense")],
        }.items():
            names = {r["club"] for s in load_registry(country)["seasons"] for r in s["rows"]}
            for pair in pairs:
                self.assertTrue(set(pair) <= names)
