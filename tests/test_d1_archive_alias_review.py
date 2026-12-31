import json
from pathlib import Path
from collections import defaultdict
import unittest

from experiments.academy import d1_archive_alias_review as audit

ROOT = Path(__file__).resolve().parents[1]
YEARS = range(2021, 2026)
CASES = (
    ("PT", "Académico Viseu", [], [2,2,2,2,2]),
    ("PT", "Alverca", [2024,2025], [3,3,3]),
    ("NL", "FC Groningen", [], [1,1,2,1,1]),
    ("NL", "Excelsior", [], [2,1,1,2,1]),
    ("DK", "Lyngby", [], [2,1,1,1,2]),
    ("DK", "Sønderjyske", [], [1,2,2,1,1]),
    ("GR", "Kifisia FC", [], [2,2,1,2,1]),
    ("GR", "Iraklis", [], [2,2,2,2,2]),
)


class D1ArchiveAliasReviewTests(unittest.TestCase):
    def setUp(self):
        self.history = defaultdict(list)
        for country, filename in (
            ("PT", "portugal"), ("NL", "netherlands"),
            ("DK", "denmark"), ("GR", "greece"),
        ):
            p = ROOT / "experiments" / "academy" / (filename + "_sporting_history.json")
            d = json.loads(p.read_text())
            for table in d["seasons"]:
                self.history[country, table["division"]].append((p.name, d["review_date"], table))

    def test_exact_archives_and_lower_tiers(self):
        reused = lower = 0
        for country, name, known, tiers in CASES:
            with self.subTest(name=name):
                path = [{"season_start": y} for y in known]
                a, b = audit.review(self.history, country, 1, name, YEARS, "2026-12-31", path)
                rows = sorted(a+b, key=lambda x:x["season_start"])
                self.assertEqual([r["division"] for r in rows], tiers)
                self.assertEqual(sorted(known + [r["season_start"] for r in rows]), list(YEARS))
                self.assertTrue(all(r["admission_use"] is False for r in rows))
                self.assertEqual(audit.review(self.history, country, 1, name, YEARS, "2026-12-31", path+rows), ([],[]))
                self.assertEqual(audit.review(self.history, country, 1, name, YEARS, "2026-12-30", path), ([],[]))
                self.assertEqual(audit.review(self.history, country, 2, name, YEARS, "2026-12-31", path), ([],[]))
                if country == "GR":
                    self.assertTrue(all("rank_in_archived_stage" not in r for r in a if r["division"] == 2))
                reused += len(a)
                lower += len(b)
        self.assertEqual((reused, lower), (35, 3))

    def test_iraklis_distinct_and_ambiguity_fails_closed(self):
        a,b = audit.review(self.history, "GR", 1, "Iraklis", YEARS, "2026-12-31", [])
        self.assertEqual({r["club"] for r in a}, {"Iraklis Thessaloniki"})
        self.assertEqual(b, [])
        self.assertEqual(audit.review(self.history, "GR", 1, "Iraklis Larissas", YEARS, "2026-12-31", []), ([],[]))
        for _, _, table in self.history["GR",2]:
            if table["season_start"] == 2022 and table["group"] == "North":
                next(r for r in table["rows"] if r["club"] == "Iraklis Larissas")["club"] = "Iraklis"
        self.assertEqual(audit.review(self.history, "GR", 1, "Iraklis", YEARS, "2026-12-31", []), ([],[]))
