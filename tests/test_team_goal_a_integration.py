import asyncio
import json
from pathlib import Path
import unittest

from app.main import app, experimental_team_goal_a, team_goal_a_dashboard, research_dashboard, root, experimental_team_goal_a_documentary


class VersionAIntegration(unittest.TestCase):
    def test_isolated_routes_and_frozen_manifest(self):
        manifest=json.loads((Path(__file__).resolve().parents[1]/"experiments"/"team_goal_a"/"report.json").read_text())
        d=experimental_team_goal_a()
        self.assertEqual(d,manifest)
        self.assertEqual(d["production_selections"],0)
        self.assertEqual(d["strict"]["cohort"]["n"],0)
        self.assertIsNone(d["strict"]["cohort"]["rate_pct"])
        self.assertEqual(d["validation_status"],"unvalidated")
        self.assertEqual(d["proxy_audit"]["cohort"]["n"],sum(x["n"] for x in d["proxy_audit"]["groups"].values()))
        self.assertIn("/api/experimental/team-goal-a",app.openapi()["paths"])

    def test_dedicated_link_in_primary_dashboard(self):
        self.assertIn(b"/research/team-goal-a",asyncio.run(research_dashboard()).body)
        self.assertIn(b'href="/research/team-goal-a"',asyncio.run(root()).body)
        self.assertNotIn(b"/api/experimental/",asyncio.run(root()).body)
        self.assertIn(b'aria-current="page"',asyncio.run(team_goal_a_dashboard()).body)
        self.assertIn(b"/api/experimental/team-goal-a",asyncio.run(team_goal_a_dashboard()).body)

    def test_documentary_api_does_not_promote_candidates(self):
        d=experimental_team_goal_a_documentary()
        self.assertEqual(d["production_selections"],0)
        self.assertEqual(d["strict_added"],0)
        self.assertEqual(d["review_queue_count"],d["context_documented_count"]+d["context_pending_count"])
        self.assertIn("/api/experimental/team-goal-a/documentary",app.openapi()["paths"])

if __name__=="__main__":
    unittest.main()
