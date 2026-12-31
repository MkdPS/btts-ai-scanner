import unittest

from experiments.academy.spain_lower_tier_membership import GROUPS, evidence


class SpainLowerTierMembershipTests(unittest.TestCase):
    def test_inventory(self):
        pairs = [(year, club) for year, _, _, _, clubs in GROUPS for club in clubs]
        self.assertEqual(len(pairs), 30)
        self.assertEqual(len(set(pairs)), 30)
        self.assertEqual(len({club for _, club in pairs}), 10)

    def test_sabadell_path(self):
        rows = evidence("ES", 2, "Sabadell", range(2021, 2026), "2026-12-31", [])
        self.assertEqual([r["division"] for r in rows], [3, 3, 3, 4, 3])
        self.assertEqual(rows[3]["source_type"], "official_final_table")
        self.assertTrue(all(r["admission_use"] is False for r in rows))
        self.assertTrue(all("rank" not in r and "market_rank" not in r for r in rows))

    def test_celta_rename_not_first_team(self):
        rows = evidence("ES", 2, "Celta Fortuna", range(2021, 2026), "2026-12-31", [])
        self.assertEqual([r["division"] for r in rows], [3] * 5)
        for name in ("Celta Vigo", "Celta B", "Real Sociedad"):
            self.assertEqual(evidence("ES", 2, name, [2021], "2026-12-31", []), [])

    def test_scope_and_conflict_guard(self):
        for country, division, name, cutoff in [
            ("ES", 1, "Eldense", "2026-12-31"),
            ("PT", 2, "Eldense", "2026-12-31"),
            ("ES", 2, "ELDENSE", "2026-12-31"),
            ("ES", 2, "Eldense", "2026-12-30"),
            ("ES", 2, "Eldense", "invalid"),
        ]:
            self.assertEqual(evidence(country, division, name, [2021], cutoff, []), [])
        self.assertEqual(evidence("ES", 2, "Eldense", [2023], "2026-12-31", []), [])
        self.assertEqual(evidence("ES", 2, "Eldense", [2021], "2026-12-31",
                                  [{"season_start": 2021, "division": 2}]), [])


if __name__ == "__main__":
    unittest.main()
