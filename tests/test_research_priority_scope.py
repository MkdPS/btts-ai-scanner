"""Protect the priority-research policy without changing archived evidence or scanner gates."""
import json
from pathlib import Path
import unittest

from experiments.academy.research_priorities import (
    PRIORITY, EXCLUDED_RESEARCH, research_status, unmapped_roster_review,
)

ROOT = Path(__file__).resolve().parents[1]


class ResearchPriorityScopeTests(unittest.TestCase):
    def test_priority_and_excluded_scope_match_archived_policy(self):
        scope = json.loads((ROOT / "docs/league-acceleration-scope-approved-2026-12-22.json").read_text())
        rows = {(r["country"], r["division"]): r for r in scope["rows"]}
        self.assertEqual(len(rows), 41)
        self.assertEqual(PRIORITY, {("CH", 1), ("BE", 1)})
        self.assertEqual({k for k in rows if research_status(*k) == "priority"}, PRIORITY)
        self.assertEqual({k for k, r in rows.items() if r["status"] == "excluded_by_user"},
                         EXCLUDED_RESEARCH - {("TR", 2)})
        self.assertEqual(sum(research_status(*k) == "queued_for_review" for k in rows), 31)
        self.assertEqual(research_status("TR", 2), "excluded_by_user")
        self.assertTrue(all(not r["activation"] and not r["certified"] for r in rows.values()))

    def test_portugal_d2_stays_unmapped_and_evidence_preserved(self):
        data = json.loads((ROOT / "experiments/academy/provider_catalogue_audit_2026-12-21.json").read_text())
        entry = next(r for r in data["entries"] if (r["country"], r["division"]) == ("PT", 2))
        self.assertEqual(entry["status"], "not_identified_in_cache")
        self.assertIsNone(entry["provider"])
        review = unmapped_roster_review("PT", 2)
        self.assertEqual(review["reviewed"], "2026-12-21")
        self.assertEqual(len(set(review["official_roster"])), 18)
        self.assertEqual(review["reserve_teams"], 3)
        self.assertEqual(review["alternative_source_candidate"]["status"], "official_public_sample_only")
        self.assertEqual(research_status("PT", 2), "excluded_by_user")


if __name__ == "__main__":
    unittest.main()
