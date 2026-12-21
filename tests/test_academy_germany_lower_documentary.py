import copy
import json
import unittest

from experiments.academy import germany_lower_documentary as lower


class GermanLowerTierDocumentaryTest(unittest.TestCase):
    def setUp(self):
        self.base = json.loads(lower.BASE_REGISTRY.read_text(encoding="utf-8"))
        self.registry = json.loads(lower.REGISTRY.read_text(encoding="utf-8"))

    def test_complete_rank_histories_and_partial_stats(self):
        stats = lower.load_registry()
        self.assertEqual(stats, dict(clubs=44, club_seasons=220, complete_rank_histories=44,
                                    d3_rows=34, d4_rows=6, rank_only_rows=3, full_stat_rows=217,
                                    complete_top_two_histories=29, strict_classifications=0,
                                    production_selections=0))

    def test_no_overwriting_top_two_membership(self):
        record = self.registry["seasons"][0]["rows"][0]
        record["club"] = self.base["seasons"][0]["rows"][0]["club"]
        with self.assertRaisesRegex(ValueError, "cannot replace D1/D2"):
            lower.summarize(self.registry, self.base)

    def test_rank_only_does_not_invent_statistics_or_classification(self):
        table = next(t for t in self.registry["seasons"] if t["source_type"] == "official_club_season_rank")
        for field in ("played", "points", "top"):
            changed = copy.deepcopy(self.registry)
            target = next(t for t in changed["seasons"] if t["source_url"] == table["source_url"])
            target["rows"][0][field] = 4
            with self.assertRaisesRegex(ValueError, "unexpected fields"):
                lower.summarize(changed, self.base)

    def test_exception_and_coverage_required(self):
        changed = copy.deepcopy(self.registry)
        changed["exceptions"].pop()
        with self.assertRaisesRegex(ValueError, "missing documented exceptions"):
            lower.summarize(changed, self.base)
        self.registry["seasons"][0]["rows"].pop()
        with self.assertRaisesRegex(ValueError, "missing club-seasons"):
            lower.summarize(self.registry, self.base)

    def test_wrong_tier_or_points_rejected(self):
        changed = copy.deepcopy(self.registry)
        changed["seasons"][0]["division"] = 1
        with self.assertRaises(ValueError):
            lower.summarize(changed, self.base)
        self.registry["seasons"][0]["rows"][0]["played"] = 38
        with self.assertRaisesRegex(ValueError, "invalid points or match count"):
            lower.summarize(self.registry, self.base)
