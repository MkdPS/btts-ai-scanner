import unittest
from datetime import datetime, timezone
from experiments.academy.structural_coverage_v3 import build
from experiments.academy.structural_dossiers_v3 import names, ROOT
import json


class ItalyD2RosterIdentityTests(unittest.TestCase):
    def test_exact_duplicate_names_held_without_choosing_provider_id(self):
        archive = json.loads((ROOT / "docs/italy-d2-roster-crosscheck-2026-12-30.json").read_text())
        self.assertEqual(names("IT", 2, "Vicenza"), names("IT", 2, "LR Vicenza"))
        self.assertNotEqual(names("IT", 1, "Vicenza"), names("IT", 1, "LR Vicenza"))
        self.assertEqual(archive["archived_final_table_crosscheck"]["matched_rows"], 100)
        conflict = archive["identity_conflict"]
        teams = {tid: {"team_name": name} for tid, name in zip(conflict["provider_ids"], conflict["names"])}
        teams["other"] = {"team_name": "Palermo"}
        league = archive["league_id"]
        now = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)
        scope = {"rows": [dict(country="IT", division=2, provider_id=league, status="provider_candidate_with_matches")]}
        cache = {"generated_at": now.isoformat(), "leagues": {league: {"league_id": league, "season": archive["season"], "teams": teams}}}
        report = build(scope, cache, now)
        clubs = {c["team_id"]: c for c in report["leagues"][0]["clubs"]}
        for tid in conflict["provider_ids"]:
            self.assertEqual(clubs[tid]["status"], "identity_unresolved")
            self.assertFalse(clubs[tid]["certified"])
        self.assertEqual(clubs["other"]["status"], "review_pending")
        self.assertFalse(report["production_activation"])
