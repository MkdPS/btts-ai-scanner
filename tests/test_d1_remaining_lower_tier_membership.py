import unittest
from experiments.academy import d1_remaining_lower_tier_membership as audit

YEARS = range(2021, 2026)
CASES = (
    ("EN", "Ipswich Town", [2023, 2024, 2025], [3, 3]),
    ("EN", "Sunderland", [2022, 2023, 2024, 2025], [3]),
    ("FR", "Le Mans", [2025], [3, 3, 3, 3]),
    ("DE", "Elversberg", [2023, 2024, 2025], [4, 3]),
    ("BE", "RAAL La Louvière", [2024, 2025], [4, 3, 3]),
    ("SC", "Falkirk", [2024, 2025], [3, 3, 3]),
    ("IL", "Ironi Tiberias", [2022, 2023, 2024, 2025], [3]),
)


class D1RemainingLowerTierTests(unittest.TestCase):
    def test_exact_inventory(self):
        keys = [r[:3] for r in audit.RECORDS]
        self.assertEqual(len(keys), 16)
        self.assertEqual(len(set(keys)), 16)
        self.assertEqual(len({r[:2] for r in keys}), 7)

    def test_complete_paths(self):
        for country, name, known, tiers in CASES:
            with self.subTest(name=name):
                path = [{"season_start": y} for y in known]
                rows = audit.evidence(country, 1, name, YEARS, "2026-12-31", path)
                self.assertEqual([r["division"] for r in rows], tiers)
                self.assertEqual(sorted(known + [r["season_start"] for r in rows]), list(YEARS))
                self.assertTrue(all(r["admission_use"] is False and "rank" not in r and "market_rank" not in r for r in rows))
                self.assertEqual(audit.evidence(country, 1, name, YEARS, "2026-12-31", path + rows), [])
                self.assertEqual(audit.evidence(country, 2, name, YEARS, "2026-12-31", path), [])
                self.assertEqual(audit.evidence(country, 1, name, YEARS, "2026-12-30", path), [])
                self.assertEqual(audit.evidence(country, 1, name, YEARS, None, path), [])
        self.assertEqual(audit.evidence("BE", 1, "R.A.A. Louviéroise", YEARS, "2026-12-31", []), [])
        self.assertEqual(audit.evidence("EN", 1, "Le Mans", YEARS, "2026-12-31", []), [])
