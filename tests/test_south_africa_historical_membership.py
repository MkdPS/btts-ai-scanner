import json
from pathlib import Path
import unittest
from collections import defaultdict

from experiments.academy import south_africa_historical_membership as za

ROOT = Path(__file__).resolve().parents[1]
YEARS = range(2021, 2026)
KNOWN = {
    "Kruger United": [2024, 2025], "Richards Bay": [],
    "Milford FC": [2023, 2024, 2025], "Siwelele": [],
    "Durban City": [2021, 2022, 2024, 2025],
}


class SouthAfricaMembershipTests(unittest.TestCase):
    def setUp(self):
        self.history = defaultdict(list)
        for path, key in (
            ("experiments/academy/south_africa_d1_sporting_history.json", "seasons"),
            ("docs/priority-d2-rosters-2026-12-27.json", "tables"),
        ):
            src = ROOT / path
            doc = json.loads(src.read_text())
            for t in doc[key]:
                if t.get("country", doc.get("country")) == "ZA":
                    self.history["ZA", t["division"]].append((src.name, doc["review_date"], t))

    def test_inventory(self):
        counts = []
        reused = new = notes = 0
        for name, known in KNOWN.items():
            a, b = za.review(self.history, "ZA", 1, name, YEARS, "2026-12-31",
                             [{"season_start": y} for y in known])
            n = za.foundation_notes("ZA", 1, name, YEARS, "2026-12-31")
            covered = sorted(known + [r["season_start"] for r in a+b])
            self.assertEqual(sorted(covered + [r["season_start"] for r in n]), list(YEARS))
            self.assertTrue(all(r["admission_use"] is False for r in a+b+n))
            counts.append(len(covered))
            reused += len(a)
            new += len(b)
            notes += len(n)
        self.assertEqual((reused, new, notes, counts), (7, 3, 6, [3, 5, 5, 1, 5]))

    def test_no_predecessor_transfer(self):
        a,b = za.review(self.history, "ZA", 1, "Siwelele", YEARS, "2026-12-31", [])
        self.assertEqual([(r["season_start"], r["club"]) for r in a], [(2025, "Siwelele FC")])
        self.assertEqual(b, [])
        a,b = za.review(self.history, "ZA", 1, "Milford FC", YEARS, "2026-12-31", [])
        self.assertNotIn("Uthongathi", [r["club"] for r in a])
        self.assertEqual([r["source_type"] for r in b], ["secondary_documentary_table", "official_club_season_history"])

    def test_date_scope_and_ambiguity(self):
        self.assertEqual(za.foundation_notes("ZA", 1, "Kruger United", YEARS, "2026-12-30"), [])
        self.assertEqual(za.review(self.history, "ZA", 2, "Richards Bay", YEARS, "2026-12-31", []), ([], []))
        for _, _, t in self.history["ZA", 2]:
            if t["season_start"] == 2025:
                t["rows"][-1]["club"] = "Siwelele"
        self.assertEqual(za.review(self.history, "ZA", 1, "Siwelele", YEARS, "2026-12-31", []), ([], []))


if __name__ == "__main__":
    unittest.main()
