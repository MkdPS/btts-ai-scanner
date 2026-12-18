import unittest
from app.prospective_audit import build_prospective_audit, timestamp

KO = "2026-12-18T18:00:00Z"
PRE = "2026-12-18T17:00:00Z"
POST = "2026-12-18T19:25:00Z"
END = "2026-12-18T20:00:00Z"


def snapshot(market="BTTS", **kw):
    return dict(match_id="m", scanner=market, model_version="v1", score=80,
                selected=True, threshold=75, evaluated_at=PRE,
                kickoff_datetime_utc=KO, **kw)


def result(market="BTTS", **kw):
    row = dict(match_id="m", scanner=market, status="settled", settled_at=END,
               kickoff_datetime_utc=KO, evaluated_at=PRE, final_score={"home":1,"away":1},
               goal_times=[{"minute":12,"minute_added":0},{"minute":80,"minute_added":0}])
    row.update(kw)
    return row


def report(snapshots, evaluations=None, selections=None):
    return build_prospective_audit(dict(model_snapshots=snapshots, evaluations=evaluations or [],
                                        selections=selections or []))


class AuditTests(unittest.TestCase):
    def test_strict_timestamp(self):
        for value in ("2026-12-18","2026-12-18T18:00:00",None):
            self.assertIsNone(timestamp(value))
        self.assertIsNotNone(timestamp(KO))

    def test_reconstructs_btts_from_final_not_legacy_decision(self):
        r=report([snapshot()], [result(market_outcome="lost")])
        self.assertEqual(r["markets"]["BTTS"]["v1"]["selected"]["won"],1)
        self.assertEqual(r["markets"]["BTTS"]["v1"]["legacy_scan_time"],1)

    def test_post_kickoff_and_exact_kickoff_excluded(self):
        for at in (KO,POST):
            row=snapshot();row["evaluated_at"]=at
            r=report([row],[result(evaluated_at=at)])
            self.assertEqual(r["markets"]["BTTS"],{})
            self.assertEqual(r["raw_post_kickoff_records"]["evaluations"],1)

    def test_duplicate_matches_and_versions(self):
        a=snapshot();b=dict(a,evaluated_at="2026-12-18T17:30:00Z",score=50,selected=False)
        c=dict(a,model_version="v2")
        r=report([b,c,a],[result()])
        self.assertEqual(r["markets"]["BTTS"]["v1"]["all"]["observed"],1)
        self.assertEqual(r["markets"]["BTTS"]["v1"]["selected"]["won"],1)
        self.assertEqual(r["markets"]["BTTS"]["v2"]["selected"]["won"],1)
        self.assertEqual(r["exclusions"]["later_observation_same_match_version"],1)

    def test_conflicting_kickoff_or_final_scores(self):
        a=result(kickoff_datetime_utc="2026-12-18T18:30:00Z")
        self.assertEqual(report([snapshot()],[a])["markets"]["BTTS"],{})
        b=result(final_score={"home":0,"away":1})
        r=report([snapshot()],[result(),b])
        self.assertEqual(r["markets"]["BTTS"]["v1"]["selected"]["unresolved"],1)

    def test_invalid_decision_and_version(self):
        a=dict(snapshot(),score=74)
        b=dict(snapshot(),model_version=None)
        r=report([a,b])
        self.assertEqual(r["markets"]["BTTS"],{})
        self.assertEqual(r["exclusions"],{"invalid_decision":1,"missing_version":1})

    def test_first_half_requires_reconciled_event_count(self):
        a=snapshot("First Half Goal")
        result_bad=result("First Half Goal",goal_times=[])
        r=report([a],[result_bad])
        self.assertEqual(r["markets"]["First Half Goal"]["v1"]["selected"]["unresolved"],1)
        r=report([a],[result("First Half Goal")])
        self.assertEqual(r["markets"]["First Half Goal"]["v1"]["selected"]["won"],1)

    def test_live_requires_clock_score_and_exact_type(self):
        a=dict(snapshot("Late Goal"),evaluated_at=POST,prediction_type="pre_match")
        r=report([a],[result("Late Goal",prediction_type="pre_match")])
        self.assertEqual(r["markets"]["Late Goal"],{})
        self.assertEqual(r["raw_nonlive_late_goal_records"]["evaluations"],1)

    def test_live_same_minute_goal_resolved_by_observed_score(self):
        a=dict(snapshot("Late Goal"),evaluated_at=POST,observed_at=POST,
               prediction_type="live_75_plus",minute=80,stoppage_time_elapsed=0,
               observed_score={"home":1,"away":0})
        r=report([a],[result("Late Goal",prediction_type="live_75_plus")])
        self.assertEqual(r["markets"]["Late Goal"]["v1"]["selected"]["won"],1)
        a["observed_score"]={"home":1,"away":1}
        r=report([a],[result("Late Goal",prediction_type="live_75_plus")])
        self.assertEqual(r["markets"]["Late Goal"]["v1"]["selected"]["lost"],1)
        a["observed_score"]={"home":0,"away":0}
        r=report([a],[result("Late Goal",prediction_type="live_75_plus")])
        self.assertEqual(r["markets"]["Late Goal"]["v1"]["selected"]["unresolved"],1)

    def test_stoppage_clock_and_stale_observation(self):
        a=dict(snapshot("Late Goal Timing"),evaluated_at=POST,observed_at=POST,
               prediction_type="live_timing",minute=90,stoppage_time_elapsed=3,
               observed_score={"home":1,"away":0})
        row=result("Late Goal Timing",goal_times=[{"minute":12,"minute_added":0},{"minute":90,"minute_added":2}])
        r=report([a],[row])
        self.assertEqual(r["markets"]["Late Goal Timing"]["v1"]["selected"]["unresolved"],1)
        a["observed_at"]="2026-12-18T19:20:00Z"
        self.assertEqual(report([a],[row])["exclusions"]["stale_live_observation"],1)

if __name__ == "__main__":
    unittest.main()
