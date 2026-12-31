import unittest

from experiments.academy.france_lower_tier_membership import GROUPS, evidence


class FranceLowerTierMembershipTests(unittest.TestCase):
    def test_inventory(self):
        pairs = [(year, club) for year, _, _, _, _, _, clubs in GROUPS for club in clubs]
        self.assertEqual(len(pairs), 19)
        self.assertEqual(len(set(pairs)), 19)
        self.assertEqual(len({club for _, club in pairs}), 8)

    def test_boulogne_path(self):
        rows = evidence("FR", 2, "Boulogne", range(2021, 2026), "2026-12-31",
                        [{"season_start": 2025, "division": 2}])
        self.assertEqual([(r["season_start"], r["division"]) for r in rows],
                         [(2021, 3), (2022, 4), (2023, 4), (2024, 3)])
        self.assertEqual([r["group"] for r in rows], [None, "B", "C", None])
        self.assertTrue(all(r["admission_use"] is False for r in rows))
        self.assertTrue(all("rank" not in r and "market_rank" not in r for r in rows))
        self.assertEqual(rows[1]["source_type"], "official_final_table")

    def test_scope_and_conflicts(self):
        for country, division, name, cutoff in [
            ("FR", 1, "Boulogne", "2026-12-31"),
            ("BE", 2, "Boulogne", "2026-12-31"),
            ("FR", 2, "BOULOGNE", "2026-12-31"),
            ("FR", 2, "Boulogne", "2026-12-30"),
            ("FR", 2, "Boulogne", "invalid"),
        ]:
            self.assertEqual(evidence(country, division, name, [2021], cutoff, []), [])
        self.assertEqual(evidence("FR", 2, "Boulogne", [2025], "2026-12-31", []), [])
        self.assertEqual(evidence("FR", 2, "Boulogne", [2021], "2026-12-31",
                                  [{"season_start": 2021, "division": 2}]), [])

    def test_relegated_then_promoted(self):
        for name in ("Sochaux", "Dijon"):
            rows = evidence("FR", 2, name, range(2021, 2026), "2026-12-31", [])
            self.assertEqual([r["season_start"] for r in rows], [2023, 2024, 2025])


if __name__ == "__main__":
    unittest.main()
