import unittest
from datetime import datetime, timezone
from app.academy_report import corrected_review_queue,historical_report

class AcademyReportTest(unittest.TestCase):
    def test_corrected_queue_not_strict(self):
        now=datetime(2026,12,20,tzinfo=timezone.utc)
        row=dict(match_id="m1",home_team="H",away_team="A",league="L",kickoff_datetime_utc="2026-12-22T13:00:00Z",
                 evidence={"away_last_match":["2026-12-19",True,1,1],
                     "away_last_two_away":[["2026-12-01",False,1,1],["2026-12-10",False,1,2]],
                     "home_last_two_home":[["2026-12-10",True,2,1],["2026-12-16",True,2,1]],
                     "home_last_five":[[f"2026-12-{i:02}",True,2,1] for i in range(10,15)]})
        newer=dict(row,match_id="m2",evidence=dict(row["evidence"],away_last_match=["2026-12-19",False,1,1]))
        legacy={"prospective_status":"ok","prospective":{"protocol":"ldem-prospective-v1","upcoming_to_document":[row,newer]}}
        result=corrected_review_queue(legacy,now)
        self.assertEqual([x["match_id"] for x in result["rows"]],["m1"])
        self.assertIsNone(result["strict_validated"])
        self.assertFalse(corrected_review_queue(dict(legacy,prospective_status="stale"),now)["rows"])
    def test_report_counts_and_empty_strict(self):
        r=historical_report()
        self.assertGreater(r["counts"]["matches"],0)
        l=r["ldem"]
        self.assertEqual(l["previous_v1_facts"]["n"],l["corrected_facts"]["n"]+l["removed_away_setback"]["n"])
        self.assertIsNone(l["strict"]["rate_pct"])
        self.assertIsNone(r["team_goal"]["strict"]["rate_pct"])
        self.assertEqual(r["production_selections"],0)

class AcademyIntegrationTest(unittest.TestCase):
    def test_routes_and_archive_warning(self):
        import asyncio
        from app.main import app,academy_ldem_dashboard,academy_research
        from unittest.mock import patch
        self.assertIn("/api/experimental/academy",app.openapi()["paths"])
        self.assertIn("/research/ldem",app.openapi()["paths"])
        self.assertIn(b"Version corrig",asyncio.run(academy_ldem_dashboard()).body)
        with patch("app.ldem_report.load_report",return_value={"prospective_status":"stale"}), patch("app.academy_report.load_prospective_v2",return_value={"status":"waiting","report":None}):
            self.assertEqual(academy_research()["ldem_review_queue"]["status"],"unavailable")

    def test_queue_source_clock(self):
        from app.academy_report import review_queue_status
        from datetime import timedelta
        now=datetime(2026,12,20,20,tzinfo=timezone.utc)
        r={'updated_at':'2026-12-20T19:58:00Z','review_queue':{'status':'fresh','rows':[],
            'documented_exclusions':[],'scan_generated_at':'2026-12-20T19:55:00Z','history_generated_at':'2026-12-20T02:00:00Z'}}
        self.assertEqual(review_queue_status(r,now),'ok')
        self.assertEqual(review_queue_status(r,now+timedelta(minutes=46)),'stale')
        r['review_queue']['status']='unavailable';self.assertEqual(review_queue_status(r,now),'unavailable')
