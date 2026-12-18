import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.main import scan_performance
from scripts.update_performance import _append_new_model_snapshots, outcome


class QualityIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_performance_route_preserves_ledger_and_attaches_audit(self):
        payload={"selections":[],"evaluations":[],"model_snapshots":[]}
        response=MagicMock(status_code=200)
        response.json.return_value=payload.copy()
        context=AsyncMock()
        context.__aenter__.return_value.get.return_value=response
        with patch("httpx.AsyncClient",return_value=context):
            data=await scan_performance()
        self.assertEqual(data["selections"],[])
        self.assertIn("prospective_audit",data)
        self.assertEqual(data["prospective_audit"]["markets"]["Late Goal"],{})

    def test_snapshot_retains_live_evidence_and_kickoff(self):
        snapshots=[]
        scan={"generated_at":"2026-12-18T19:24:30Z","all_matches":[{
            "match_id":"m","kickoff_datetime_utc":"2026-12-18T18:00:00Z",
            "scanners":{"Late Goal":{"model_version":"v1","score":80,"selected":True,
                "prediction_type":"live_75_plus","minute":80,"observed_at":"2026-12-18T19:24:00Z",
                "observed_score":{"home":1,"away":0},"stoppage_time_elapsed":0}}}]}
        _append_new_model_snapshots(scan,snapshots)
        self.assertEqual(snapshots[0]["kickoff_datetime_utc"],scan["all_matches"][0]["kickoff_datetime_utc"])
        self.assertEqual(snapshots[0]["observed_score"],{"home":1,"away":0})
        self.assertEqual(snapshots[0]["stoppage_time_elapsed"],0)

    def test_new_live_settlement_does_not_count_already_scored_goal(self):
        match={"status":"finished","score_home":1,"score_away":1}
        events=[{"type":"goal","minute":12},{"type":"goal","minute":90,"minute_added":2}]
        entry={"scanner":"Late Goal Timing","prediction_type":"live_timing","minute":90,
               "model_snapshot":{"observed_at":"2026-12-18T19:40:00Z",
                                 "observed_score":{"home":1,"away":1},"stoppage_time_elapsed":3}}
        self.assertEqual(outcome(entry,match,events)["status"],"lost")
        entry["model_snapshot"]["observed_score"]={"home":1,"away":0}
        self.assertIsNone(outcome(entry,match,events))
        entry["model_snapshot"].pop("observed_score")
        self.assertIsNone(outcome(entry,match,events))

if __name__=="__main__":
    unittest.main()
