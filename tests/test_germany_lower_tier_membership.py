import unittest

from experiments.academy.germany_lower_tier_membership import GROUPS, evidence


class GermanyLowerTierMembershipTests(unittest.TestCase):
    def test_inventory(self):
        pairs = [(year, club) for year, _, _, _, _, clubs in GROUPS for club in clubs]
        self.assertEqual(len(pairs), 17)
        self.assertEqual(len(set(pairs)), 17)
        self.assertEqual(len({club for _, club in pairs}), 7)

    def test_cottbus_path(self):
        rows = evidence("DE", 2, "Energie Cottbus", range(2021, 2026), "2026-12-31", [])
        self.assertEqual([r["division"] for r in rows], [4, 4, 4, 3, 3])
        self.assertEqual([r["source_type"] for r in rows[:3]], ["official_match_record"] * 3)
        self.assertTrue(all(r["admission_use"] is False for r in rows))
        self.assertTrue(all("rank" not in r and "market_rank" not in r for r in rows))

    def test_osnabrueck_gap(self):
        rows = evidence("DE", 2, "VfL Osnabrück", range(2021, 2026), "2026-12-31",
                        [{"season_start": 2023, "division": 2}])
        self.assertEqual([r["season_start"] for r in rows], [2021, 2022, 2024, 2025])

    def test_scope_and_conflict_guard(self):
        for country, division, name, cutoff in [
            ("DE", 1, "Magdeburg", "2026-12-31"),
            ("AT", 2, "Magdeburg", "2026-12-31"),
            ("DE", 2, "MAGDEBURG", "2026-12-31"),
            ("DE", 2, "Magdeburg", "2026-12-30"),
            ("DE", 2, "Magdeburg", "invalid"),
        ]:
            self.assertEqual(evidence(country, division, name, [2021], cutoff, []), [])
        self.assertEqual(evidence("DE", 2, "Magdeburg", [2022], "2026-12-31", []), [])
        self.assertEqual(evidence("DE", 2, "Magdeburg", [2021], "2026-12-31",
                                   [{"season_start": 2021, "division": 2}]), [])


if __name__ == "__main__":
    unittest.main()
