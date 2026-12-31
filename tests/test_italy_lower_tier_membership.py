import unittest

from experiments.academy.italy_lower_tier_membership import GROUPS, evidence


class ItalyLowerTierMembershipTests(unittest.TestCase):
    def test_exact_reviewed_inventory(self):
        rows = [(year, club) for year, _, _, _, clubs in GROUPS for club in clubs]
        self.assertEqual(len(rows), 37)
        self.assertEqual(len(set(rows)), 37)
        self.assertEqual(len({club for _, club in rows}), 14)
        self.assertNotIn((2021, "Arezzo"), rows)
        self.assertFalse(any("Vicenza" in club for _, club in rows))

    def test_only_documentary_missing_seasons(self):
        rows = evidence("IT", 2, "Avellino", range(2021, 2026), "2026-12-31",
                        [{"season_start": 2025, "division": 2}])
        self.assertEqual([r["season_start"] for r in rows], [2021, 2022, 2023, 2024])
        self.assertTrue(all(r["division"] == 3 and r["admission_use"] is False for r in rows))
        self.assertTrue(all("rank" not in r and "market_rank" not in r for r in rows))
        self.assertEqual(rows[1]["source_type"], "official_league_schedule")

    def test_conflict_and_scope_rejected(self):
        self.assertEqual(evidence("IT", 2, "Modena", [2021], "2026-12-31",
                                  [{"season_start": 2021, "division": 2}]), [])
        for country, division, name, cutoff in [
            ("IT", 1, "Modena", "2026-12-31"),
            ("ES", 2, "Modena", "2026-12-31"),
            ("IT", 2, "MODENA", "2026-12-31"),
            ("IT", 2, "Vicenza", "2026-12-31"),
            ("IT", 2, "Modena", "2026-12-30"),
            ("IT", 2, "Modena", "invalid"),
        ]:
            self.assertEqual(evidence(country, division, name, [2021], cutoff, []), [])
        self.assertEqual([r["division"] for r in evidence("IT", 2, "Arezzo", [2021, 2022], "2026-12-31", [])], [4, 4])

    def test_group_assignment_is_not_final_rank(self):
        row, = evidence("IT", 2, "Benevento", [2025], "2026-12-31", [])
        self.assertEqual(row["source_type"], "official_group_assignment")
        self.assertEqual(row["group"], "C")
        self.assertNotIn("rank", row)


if __name__ == "__main__":
    unittest.main()
