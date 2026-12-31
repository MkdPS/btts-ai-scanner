import json
from pathlib import Path
import unittest
from collections import defaultdict
from copy import deepcopy

from experiments.academy import romania_historical_membership as ro

ROOT = Path(__file__).resolve().parents[1]
YEARS = range(2021, 2026)


def archive_history():
    history = defaultdict(list)
    for path, key in (
        ("experiments/academy/romania_d1_sporting_history.json", "seasons"),
        ("docs/priority-d2-rosters-2026-12-27.json", "tables"),
    ):
        src = ROOT / path
        doc = json.loads(src.read_text())
        for table in doc[key]:
            if table.get("country", doc.get("country")) == "RO":
                history["RO", table["division"]].append((src.name, doc["review_date"], table))
    return history


class RomaniaHistoricalMembershipTests(unittest.TestCase):
    def setUp(self):
        self.history = archive_history()

    def review(self, name, existing=(), cutoff="2026-12-31"):
        return ro.review(self.history, "RO", 1, name, YEARS, cutoff, existing)

    def test_inventory(self):
        reused = lower = 0
        for name in ro.ALIASES:
            a, b = self.review(name)
            self.assertEqual(sorted(r["season_start"] for r in a+b), list(YEARS))
            self.assertTrue(all(r["admission_use"] is False for r in a+b))
            reused += len(a)
            lower += len(b)
        self.assertEqual((reused, lower), (37, 3))

    def test_dinamo_identity(self):
        a, b = self.review("Dinamo Bucureşti")
        self.assertEqual([r["division"] for r in a], [1, 2, 1, 1, 1])
        self.assertEqual(b, [])
        self.assertNotIn("CS Dinamo București", [r["club"] for r in a])
        self.assertEqual(self.review("CS Dinamo București"), ([], []))

    def test_existing_and_cutoff(self):
        a, b = self.review("Corvinul Hunedoara", [{"season_start": 2021}, {"season_start": 2025}])
        self.assertEqual([r["season_start"] for r in a+b], [2023, 2024, 2022])
        self.assertEqual(self.review("Corvinul Hunedoara", cutoff="2026-12-30"), ([], []))
        self.assertEqual(ro.review(self.history, "RO", 2, "Corvinul Hunedoara", YEARS, "2026-12-31", []), ([], []))

    def test_conflicting_alias(self):
        self.history = deepcopy(self.history)
        for _, _, t in self.history["RO", 2]:
            if t["season_start"] == 2025:
                t["rows"][-1]["club"] = "SC Dinamo 1948 SA (București)"
        self.assertEqual(self.review("Dinamo Bucureşti"), ([], []))

    def test_no_inference_from_missing_tables(self):
        self.history["RO", 2] = []
        self.assertEqual(self.review("Corvinul Hunedoara"), ([], []))


if __name__ == "__main__":
    unittest.main()
