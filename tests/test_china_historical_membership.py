import unittest

from experiments.academy.china_historical_membership import (
    GROUPS, archived_d1_membership, evidence, foundation_notes,
)


class ChinaHistoricalMembershipTests(unittest.TestCase):
    def test_inventory(self):
        pairs = [(year, club) for year, _, _, _, clubs in GROUPS for club, _ in clubs]
        self.assertEqual(len(pairs), 27)
        self.assertEqual(len(set(pairs)), 27)
        self.assertEqual(len({club for _, club in pairs}), 10)

    def test_yunnan_and_dalian(self):
        yunnan = evidence("CN", 1, "Yunnan Yukun", range(2021, 2026), "2026-12-31", [])
        self.assertEqual([r["division"] for r in yunnan], [4, 4, 3, 2])
        dalian = evidence("CN", 1, "Dalian Yingbo", range(2021, 2026), "2026-12-31", [])
        self.assertEqual([r["historical_name"] for r in dalian], ["Dalian Duxing", "Dalian Zhixing", "Dalian Yingbo"])
        self.assertTrue(all(len(r["identity_source_urls"]) == 2 for r in dalian))
        self.assertTrue(all(r["admission_use"] is False for r in yunnan + dalian))
        self.assertTrue(all("rank" not in r and "market_rank" not in r for r in yunnan + dalian))
        self.assertEqual(evidence("CN", 1, "Dalian Pro", [2021, 2022, 2023], "2026-12-31", []), [])

    def test_archive_reuse_requires_verified_year_and_unique_final(self):
        row = dict(season=2025, source_url="https://www.rsssf.org/tablesc/china2025.html",
                   archive="china_d1_sporting_history.json", reviewed_date="2026-12-21")
        d = dict(country="CN", division=1, expected_seasons=[2024, 2025],
                 verified_d1_membership_years=[2025], secondary_final_observations=[row])
        rows = archived_d1_membership(d, "2026-12-31")
        self.assertEqual([r["season_start"] for r in rows], [2025])
        self.assertFalse(rows[0]["admission_use"])
        self.assertEqual(archived_d1_membership(dict(d, verified_d1_membership_years=[]), "2026-12-31"), [])
        self.assertEqual(archived_d1_membership(dict(d, official_final_observations=[row]), "2026-12-31"), [])
        self.assertEqual(archived_d1_membership(dict(d, country="JP"), "2026-12-31"), [])

    def test_conflict_date_and_foundation_notes(self):
        self.assertEqual(evidence("CN", 1, "Liaoning Tieren", [2021], "2026-12-31",
                                  [{"season_start": 2021, "division": 1}]), [])
        self.assertEqual(evidence("CN", 1, "Liaoning Tieren", [2021], "2026-12-30", []), [])
        self.assertEqual(evidence("CN", 2, "Liaoning Tieren", [2021], "2026-12-31", []), [])
        for name in ("Chongqing Tonglianglong", "Dalian Yingbo"):
            self.assertEqual(evidence("CN", 1, name, [2021], "2026-12-31", []), [])
            note, = foundation_notes("CN", 1, name, [2021], "2026-12-31")
            self.assertNotIn("division", note)
            self.assertFalse(note["admission_use"])


if __name__ == "__main__":
    unittest.main()
