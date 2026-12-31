import unittest
from experiments.academy import spain_lower_tier_membership as es, italy_lower_tier_membership as it, saudi_lower_tier_membership as sa

YEARS = range(2021, 2026)
CASES = (
    (es, "ES", 1, "Málaga", [2021, 2022, 2024, 2025], [3]),
    (es, "ES", 1, "Deportivo A Coruña", [2024, 2025], [3, 3, 3]),
    (es, "ES", 1, "Racing Santander", [2022, 2023, 2024, 2025], [3]),
    (it, "IT", 2, "Arezzo", [2023, 2024, 2025], [4, 4]),
    (sa, "SA", 1, "Al Riyadh", [2022, 2023, 2024, 2025], [3]),
    (sa, "SA", 1, "Neom SC", [2024, 2025], [4, 3, 3]),
    (sa, "SA", 1, "Al Diriyah", [2021, 2025], [3, 3, 3]),
)


class RemainingLowerTierTests(unittest.TestCase):
    def test_complete_paths(self):
        new = 0
        for registry, country, division, name, known, tiers in CASES:
            with self.subTest(name=name):
                path = [{"season_start": y} for y in known]
                rows = registry.evidence(country, division, name, YEARS, "2026-12-31", path)
                self.assertEqual([r["division"] for r in rows], tiers)
                self.assertEqual(sorted(known + [r["season_start"] for r in rows]), list(YEARS))
                self.assertTrue(all(r["admission_use"] is False and "rank" not in r and "market_rank" not in r for r in rows))
                self.assertEqual(registry.evidence(country, division, name, YEARS, "2026-12-30", path), [])
                self.assertEqual(registry.evidence(country, division, name, YEARS, "2026-12-31", path + rows), [])
                new += len(rows)
        self.assertEqual(new, 14)

    def test_no_alias_or_scope_leak(self):
        for name in ("Al-Saqr", "Al-Suqor", "Al Nassr", "NEOM"):
            self.assertEqual(sa.evidence("SA", 1, name, YEARS, "2026-12-31", []), [])
        self.assertEqual(sa.evidence("SA", 2, "Neom SC", YEARS, "2026-12-31", []), [])
        for name in ("Vicenza", "LR Vicenza"):
            self.assertEqual(it.evidence("IT", 2, name, YEARS, "2026-12-31", []), [])
        self.assertEqual(es.evidence("ES", 2, "Málaga", YEARS, "2026-12-31", []), [])
        self.assertTrue(all(r["identity_source_urls"] for r in sa.evidence("SA", 1, "Neom SC", YEARS, "2026-12-31", [])))
