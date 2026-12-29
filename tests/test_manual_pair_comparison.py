import copy
import json
import unittest
from experiments.academy.manual_pair_comparison import ARCHIVE, compare

class ManualPairComparisonTests(unittest.TestCase):
    def setUp(self):
        self.archive=json.loads(ARCHIVE.read_text())
        self.match=dict(match_id="scanner-id",kickoff_datetime_utc="2027-01-02T15:15:00Z",
            home_team="Girona",away_team="Sabadell",method="team_goal",side="home",missing=["stake"])
        self.report=dict(protocol="academy-v3-prospective",status="fresh",queue=[self.match,
            dict(self.match,side="away"),dict(self.match,method="ldem")],rows=[])
    def test_only_pair_suggestion_and_deduplication(self):
        r=compare(self.archive,self.report)
        self.assertEqual(r["references"],15)
        self.assertEqual(r["possible_pair_matches"],1)
        self.assertEqual(r["confirmed_fixture_identity_count"],0)
        self.assertFalse(r["production_activation"])
        self.assertFalse(r["eligible_for_performance"])
        hits=next(x for x in r["rows"] if x["status"]=="possible_pair_only")
        self.assertEqual(len(hits["possible_fixtures"]),1)
        self.assertEqual(len(hits["possible_fixtures"][0]["observations"]),2)
    def test_fail_closed_for_unverified_results_dates_or_duplicate_links(self):
        for field,value in (("result","won"),("target_team","Girona"),("kickoff_datetime_utc","2027-01-02T15:15:00Z")):
            archive=copy.deepcopy(self.archive)
            archive["references"][0][field]=value
            with self.assertRaises(ValueError):
                compare(archive,self.report)
        archive=copy.deepcopy(self.archive)
        archive["references"].append(archive["references"][0])
        with self.assertRaises(ValueError):
            compare(archive,self.report)
    def test_stale_report_rejected(self):
        with self.assertRaises(ValueError):
            compare(self.archive,dict(self.report,status="stale"))
