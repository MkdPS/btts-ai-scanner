import copy
import unittest
from datetime import datetime,timedelta,timezone,date
from app.first_half_engine import FirstHalfTeamStats,calculate_first_half_score
from app.historical_stats import build_team_history,first_half_inputs
from experiments.model_validation.first_half_shadow import capture,empty_state,report,validate_state
from experiments.model_validation.recency_shadow import samples
from experiments.model_validation.shadow import state_key

NOW=datetime(2026,12,20,10,tzinfo=timezone.utc)
LEAGUE="l_3hvsne";SEASON="2026/2027";SHA="a"*40

def get_fixture():
    archive=[];events={}
    for i in range(40):
        home,away=("h","a") if i%2 else ("a","h")
        ident=f"old-{i}"
        archive.append({"id":ident,"league_id":LEAGUE,"season":SEASON,"source_catalogue":"PitchAPI /leagues",
            "country":"GER","status":"finished","date":(date(2026,10,1)+timedelta(days=i)).isoformat(),
            "home_team_id":home,"away_team_id":away,"score_home":1,"score_away":1})
        events[ident]=[{"event_type":"goal","minute":20 if i%3 else 61,"minute_added":0,"team_id":home},
                       {"event_type":"goal","minute":35 if i%4 else 81,"minute_added":0,"team_id":away}]
    hist=build_team_history(archive,events)
    cache={"generated_at":"2026-12-20T02:00:00Z","leagues":{LEAGUE:dict(hist,league_id=LEAGUE,season=SEASON,
        events_complete=True,event_matches_verified=40)}}
    home,away=hist["teams"]["h"],hist["teams"]["a"]
    pair=first_half_inputs(home,away)
    score=calculate_first_half_score(FirstHalfTeamStats(**pair[0]),FirstHalfTeamStats(**pair[1]))["score"]
    scan={"status":"ok","scan_started_at":"2026-12-20T09:55:00Z","generated_at":"2026-12-20T09:56:00Z",
          "history_generated_at":cache["generated_at"],"all_matches":[{
          "match_id":"new","date_missing_from_provider":False,"status":"not_started","kickoff_datetime_utc":"2026-12-20T12:00:00Z",
          "research_identity":{"league_id":LEAGUE,"season":SEASON,"home_team_id":"h","away_team_id":"a"},
          "history_sample":dict(samples(home,away),event_history_complete=True),
          "scanner_inputs":{"First Half Goal":{"home":pair[0],"away":pair[1]}},
          "scanners":{"First Half Goal":{"score":score,"selected":score>=75,"threshold":75,
          "model_version":"first-half-weighted-v1","observed_at":"2026-12-20T09:55:30Z"}}}]}
    return scan,{"evaluations":[],"selections":[]},archive,cache,events

def enroll(state,data):
    return capture(state,*data,SHA,"b"*40,NOW)


class FirstHalfShadowTests(unittest.TestCase):
    def test_freeze_matched_complete_history(self):
        data=get_fixture();state=empty_state()
        self.assertEqual(enroll(state,data)["new"],1)
        original=copy.deepcopy(state)
        self.assertEqual(enroll(state,data)["new"],0)
        self.assertEqual(state,original)
        self.assertEqual(next(iter(state["observations"].values()))["verified_events"],40)

    def test_invalid_or_missing_event_cannot_be_zero(self):
        data=get_fixture();data[4].pop("old-0")
        self.assertEqual(enroll(empty_state(),data)["excluded"]["unmatched_or_incomplete_league_event_archive"],1)
        data=get_fixture();data[4]["old-0"][0]["team_id"]="unknown"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["unmatched_or_incomplete_league_event_archive"],1)

    def test_timestamp_and_input_must_match(self):
        data=get_fixture();data[3]["generated_at"]="2026-12-20T03:00:00Z"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["history_revision_mismatch_or_stale"],1)
        data=get_fixture()
        data[0]["all_matches"][0]["scanner_inputs"]["First Half Goal"]["home"]["last5_form"]+=1
        self.assertEqual(enroll(empty_state(),data)["excluded"]["historical_inputs_or_samples_disagree"],1)

    def test_already_in_archive_rejected(self):
        data=get_fixture();data[2][-1]["id"]="new"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["fixture_already_in_archive"],1)

    def test_corrupted_logistic_rejected(self):
        data=get_fixture();state=empty_state();enroll(state,data)
        state["observations"][state_key("new","First Half Goal")]["logistic_combination"]=0
        with self.assertRaises(ValueError):validate_state(state)

    def test_first_half_settlement_requires_goal_times(self):
        data=get_fixture();state=empty_state();capture_data=enroll(state,data)
        final={"match_id":"new","scanner":"First Half Goal","status":"settled",
               "kickoff_datetime_utc":"2026-12-20T12:00:00Z","settled_at":"2026-12-20T14:00:00Z",
               "final_score":{"home":1,"away":0},"goal_times":[]}
        data[1]["evaluations"].append(final)
        r=report(state,data[1],NOW+timedelta(hours=5),capture_data)
        self.assertEqual(r["unresolved"],1)
        final["goal_times"]=[{"minute":45,"minute_added":2}]
        r=report(state,data[1],NOW+timedelta(hours=5),capture_data)
        self.assertEqual(r["decided"],1)
        self.assertTrue(all(m["evaluated"]==1 for m in r["models"].values()))
        self.assertIsNone(r["models"]["current"]["brier"])


if __name__=="__main__":
    unittest.main()
