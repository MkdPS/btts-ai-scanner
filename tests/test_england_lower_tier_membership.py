import unittest

from experiments.academy.england_lower_tier_membership import GROUPS, evidence


class EnglandLowerTierMembershipTests(unittest.TestCase):
    def test_inventory(self):
        pairs = [(year, club) for year, _, _, clubs in GROUPS for club in clubs]
        self.assertEqual(len(pairs), 25)
        self.assertEqual(len(set(pairs)), 25)
        self.assertEqual(len({club for _, club in pairs}), 8)

    def test_wrexham_distinct_tiers(self):
        rows = evidence("EN", 2, "Wrexham", range(2021, 2026), "2026-12-31",
                        [{"season_start": 2025, "division": 2}])
        self.assertEqual([(r["season_start"], r["division"]) for r in rows],
                         [(2021, 5), (2022, 5), (2023, 4), (2024, 3)])
        self.assertTrue(all(r["admission_use"] is False for r in rows))
        self.assertTrue(all("rank" not in r and "market_rank" not in r for r in rows))

    def test_scope_and_conflicts(self):
        for country, division, name, cutoff in [
            ("WA", 2, "Wrexham", "2026-12-31"),
            ("EN", 1, "Wrexham", "2026-12-31"),
            ("EN", 2, "WREXHAM", "2026-12-31"),
            ("EN", 2, "Wrexham", "2026-12-30"),
            ("EN", 2, "Wrexham", "invalid"),
        ]:
            self.assertEqual(evidence(country, division, name, [2021], cutoff, []), [])
        self.assertEqual(evidence("EN", 2, "Wrexham", [2025], "2026-12-31", []), [])
        self.assertEqual(evidence("EN", 2, "Wrexham", [2021], "2026-12-31",
                                  [{"season_start": 2021, "division": 2}]), [])

    def test_full_lower_tier_history(self):
        for name in ("Lincoln City", "Bolton Wanderers"):
            rows = evidence("EN", 2, name, range(2021, 2026), "2026-12-31", [])
            self.assertEqual([r["division"] for r in rows], [3] * 5)


if __name__ == "__main__":
    unittest.main()
