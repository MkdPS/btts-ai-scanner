import copy
import unittest
from datetime import datetime,timezone,timedelta
from experiments.model_validation.shadow import capture,empty_state,report,state_key,CONFIG,validate_state

NOW=datetime(2026,12,20,10,0,tzinfo=timezone.utc)
SHA="a"*40

def snapshot():
    return {"status":"ok","scan_started_at":"2026-12-20T09:55:00Z","generated_at":"2026-12-20T09:56:00Z",
            "all_matches":[{"match_id":"m","status":"not_started","date_missing_from_provider":False,
            "kickoff_datetime_utc":"2026-12-20T12:00:00Z","scanners":{
            market:{"score":80,"selected":True,"threshold":75,"model_version":version,"observed_at":"2026-12-20T09:55:30Z"}
            for market,(version,_) in CONFIG.items()}}]}

def ledger():
    return {"evaluations":[],"selections":[]}

def final(market,score=None,ko="2026-12-20T12:00:00Z",times=None):
    return {"match_id":"m","scanner":market,"status":"settled","kickoff_datetime_utc":ko,
            "settled_at":"2026-12-20T14:00:00Z","final_score":score or {"home":1,"away":1},
            "goal_times":times if times is not None else [{"minute":20,"minute_added":0},{"minute":80,"minute_added":0}]}


class ShadowTests(unittest.TestCase):
    def test_freeze_once_both_markets(self):
        state=empty_state(); scan=snapshot()
        self.assertEqual(capture(state,scan,ledger(),SHA,NOW)["new"],2)
        original=copy.deepcopy(state)
        scan["all_matches"][0]["scanners"]["BTTS"]["score"]=90
        self.assertEqual(capture(state,scan,ledger(),SHA,NOW)["new"],0)
        self.assertEqual(state,original)

    def test_no_late_or_stale_predictions(self):
        for later in (NOW+timedelta(hours=1),NOW+timedelta(hours=2)):
            state=empty_state()
            self.assertEqual(capture(state,snapshot(),ledger(),SHA,later)["new"],0)
        scan=snapshot(); scan["all_matches"][0]["kickoff_datetime_utc"]="2026-12-20T10:09:59Z"
        self.assertEqual(capture(empty_state(),scan,ledger(),SHA,NOW)["new"],0)

    def test_duplicate_and_invalid_version_fail_closed(self):
        scan=snapshot(); scan["all_matches"]*=2
        self.assertEqual(capture(empty_state(),scan,ledger(),SHA,NOW)["new"],0)
        scan=snapshot(); scan["all_matches"][0]["scanners"]["BTTS"]["model_version"]="future"
        state=empty_state()
        self.assertEqual(capture(state,scan,ledger(),SHA,NOW)["new"],1)
        self.assertNotIn(state_key("m","BTTS"),state["observations"])

    def test_already_settled_rejected(self):
        data=ledger(); data["evaluations"]=[final("BTTS")]
        state=empty_state()
        capture(state,snapshot(),data,SHA,NOW)
        self.assertNotIn(state_key("m","BTTS"),state["observations"])

    def test_both_model_metrics_same_resolved_cohort(self):
        state=empty_state(); info=capture(state,snapshot(),ledger(),SHA,NOW)
        data=ledger(); data["evaluations"]=[final("BTTS"),final("First Half Goal")]
        result=report(state,data,NOW+timedelta(hours=5),info)
        for market in CONFIG:
            models=result["markets"][market]["models"]
            self.assertEqual(models["current"]["evaluated"],1)
            self.assertEqual(models["calibrated_current"]["evaluated"],1)
        self.assertIsNone(result["markets"]["First Half Goal"]["models"]["current"]["brier"])
        self.assertEqual(result["markets"]["BTTS"]["models"]["current"]["won"],1)

    def test_conflicts_and_missing_events_remain_unresolved(self):
        state=empty_state(); info=capture(state,snapshot(),ledger(),SHA,NOW)
        data=ledger(); data["evaluations"]=[final("BTTS"),final("BTTS",{"home":0,"away":2}),
                                           final("First Half Goal",times=[])]
        result=report(state,data,NOW+timedelta(hours=5),info)
        for market in CONFIG:
            self.assertEqual(result["markets"][market]["unresolved"],1)
            self.assertIsNone(result["markets"][market]["models"]["current"]["hit_rate"])

    def test_changed_frozen_scores_rejected(self):
        state=empty_state(); capture(state,snapshot(),ledger(),SHA,NOW)
        state["observations"][state_key("m","BTTS")]["calibrated_current"]=99
        with self.assertRaises(ValueError):
            validate_state(state)

if __name__=="__main__":
    unittest.main()
