import copy
import json
import unittest

from experiments.academy.germany_documentary import REGISTRY, load_registry, summarize


class GermanyDocumentaryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_inventory(self):
        self.assertEqual(load_registry(), {
            "tables": 10, "club_seasons": 180, "clubs": 44,
            "complete_top_two_histories": 29, "league_qualification_rights": 35,
            "other_route_rights": 2, "financial_clubs": 2, "financial_series": 3,
            "strict_classifications": 0, "production_selections": 0,
        })

    def test_invalid_points_and_missing_club(self):
        for action in (lambda r: r["seasons"][0]["rows"][0].update(points=0),
                       lambda r: r["seasons"][0]["rows"].pop()):
            d = copy.deepcopy(self.data)
            action(d)
            with self.assertRaises(ValueError):
                summarize(d)

    def test_no_inferred_class_or_duplicate_membership(self):
        for action in (lambda r: r["seasons"][0]["rows"][0].update(structural_level=1),
                       lambda r: r["seasons"][1]["rows"][0].update(club=r["seasons"][0]["rows"][0]["club"])):
            d = copy.deepcopy(self.data)
            action(d)
            with self.assertRaises(ValueError):
                summarize(d)

    def test_qualification_routes_do_not_mix(self):
        d = copy.deepcopy(self.data)
        q = d["qualification"][0]
        self.assertEqual(q["other_route"][0]["club"], "Eintracht Frankfurt")
        q["ucl"].append(q["other_route"].pop()["club"])
        with self.assertRaises(ValueError):
            summarize(d)

    def test_future_evidence_rejected(self):
        d = copy.deepcopy(self.data)
        d["finance"][0]["seasons"][0]["published_date"] = "2026-12-22"
        with self.assertRaises(ValueError):
            summarize(d)

    def test_missing_lower_tier_never_implies_a_rank(self):
        seasons = [s for s in self.data["seasons"] if any(r["club"] == "SV Elversberg" for r in s["rows"])]
        self.assertEqual([s["season_start"] for s in seasons], [2023, 2024, 2025])
        self.assertEqual(self.data["strict_classifications"], 0)


if __name__ == "__main__":
    unittest.main()
