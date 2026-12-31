import json
from pathlib import Path
import unittest
from collections import defaultdict

from experiments.academy import turkey_historical_membership as tr

ROOT = Path(__file__).resolve().parents[1]
YEARS = range(2021, 2026)
KNOWN = {
    "Rizespor": [], "Kocaelispor": [2021, 2023, 2024, 2025],
    "Çorum FK": [2023, 2024, 2025], "Amed Sportif": [], "Erzurumspor FK": [],
}


class TurkeyMembershipTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / "experiments/academy/turkey_sporting_history.json"
        doc = json.loads(path.read_text())
        self.history = defaultdict(list)
        for t in doc["seasons"]:
            self.history["TR", t["division"]].append((path.name, doc["review_date"], t))

    def test_inventory(self):
        reused = new = 0
        for name, known in KNOWN.items():
            a, b = tr.review(self.history, "TR", 1, name, YEARS, "2026-12-31",
                             [{"season_start": y} for y in known])
            self.assertEqual(sorted(known + [r["season_start"] for r in a+b]), list(YEARS))
            self.assertTrue(all(r["admission_use"] is False for r in a+b))
            self.assertTrue(all(r["division"] == 3 and r["league"] == "TFF 2. Lig" for r in b))
            reused += len(a)
            new += len(b)
        self.assertEqual((reused, new), (12, 6))

    def test_identity(self):
        a, b = tr.review(self.history, "TR", 1, "Erzurumspor FK", YEARS, "2026-12-31", [])
        self.assertEqual([r["division"] for r in a], [2]*5)
        self.assertTrue(all(r["identity_source_urls"] for r in a))
        self.assertEqual(b, [])
        self.assertEqual(tr.review(self.history, "TR", 1, "Erzurumspor", YEARS, "2026-12-31", []), ([], []))

    def test_cutoff_and_scope(self):
        self.assertEqual(tr.review(self.history, "TR", 1, "Amed Sportif", YEARS, "2026-12-30", []), ([], []))
        self.assertEqual(tr.review(self.history, "TR", 2, "Amed Sportif", YEARS, "2026-12-31", []), ([], []))

    def test_ambiguity_fails_closed(self):
        for _, _, t in self.history["TR", 2]:
            if t["season_start"] == 2025:
                t["rows"][-1]["club"] = "Erzurumspor FK"
        self.assertEqual(tr.review(self.history, "TR", 1, "Erzurumspor FK", YEARS, "2026-12-31", []), ([], []))


if __name__ == "__main__":
    unittest.main()
