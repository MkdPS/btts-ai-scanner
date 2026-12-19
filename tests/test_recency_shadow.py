import copy
import unittest
from datetime import datetime,timedelta,timezone,date
from app.historical_stats import build_team_history,btts_inputs
from app.engine import btts_probability
from experiments.model_validation.recency_shadow import capture,empty_state,report,samples,validate_state
from experiments.model_validation.shadow import state_key

NOW=datetime(2026,12,20,10,tzinfo=timezone.utc)
ARCHIVE_SHA="a"*40
SCAN_SHA="b"*40
LEAGUE="l_3hvsne"
SEASON="2026/2027"

def fixture():
    games=[]
    for i in range(40):
        home,away=("h","a") if i%2 else ("a","h")
        games.append({"id":f"old-{i}","league_id":LEAGUE,"season":SEASON,"source_catalogue":"PitchAPI /leagues",
                      "country":"GER","status":"finished","date":(date(2026,10,1)+timedelta(days=i)).isoformat(),
                      "home_team_id":home,"away_team_id":away,"score_home":i%3+1,"score_away":i%2})
    hist=build_team_history(games,{})
    history_time="2026-12-20T02:00:00Z"
    cache={"generated_at":history_time,"leagues":{LEAGUE:dict(hist,league_id=LEAGUE,season=SEASON)}}
    home,away=hist["teams"]["h"],hist["teams"]["a"]
    inp=btts_inputs(home,away,hist["league_average_goals_per_team_match"])
    score=btts_probability(**inp)
    scan={"status":"ok","scan_started_at":"2026-12-20T09:55:00Z","generated_at":"2026-12-20T09:56:00Z",
          "history_generated_at":history_time,"all_matches":[{
          "match_id":"new","date_missing_from_provider":False,"status":"not_started","kickoff_datetime_utc":"2026-12-20T12:00:00Z",
          "research_identity":{"league_id":LEAGUE,"season":SEASON,"home_team_id":"h","away_team_id":"a"},
          "history_sample":samples(home,away),"scanner_inputs":{"BTTS":inp},"scanners":{"BTTS":{
          "score":score,"selected":score>=75,"threshold":75,"model_version":"btts-poisson-venue-v1",
          "observed_at":"2026-12-20T09:55:30Z"}}}]}
    return scan,{"evaluations":[],"selections":[]},games,cache


def enroll(state,fixture_data):
    return capture(state,*fixture_data,SCAN_SHA,ARCHIVE_SHA,NOW)


class RecencyShadowTests(unittest.TestCase):
    def test_exact_history_and_first_observation(self):
        data=fixture();state=empty_state()
        self.assertEqual(enroll(state,data)["new"],1)
        original=copy.deepcopy(state)
        self.assertEqual(enroll(state,data)["new"],0)
        self.assertEqual(state,original)
        row=next(iter(state["observations"].values()))
        self.assertEqual(row["archive_cutoff_utc"],"2026-12-19")
        self.assertEqual(row["archive_commit"],ARCHIVE_SHA)
        self.assertEqual(row["archive_league_matches"],40)

    def test_metadata_absent_never_join_by_names(self):
        data=fixture()
        data[0]["all_matches"][0].pop("research_identity")
        state=empty_state()
        outcome=enroll(state,data)
        self.assertEqual(outcome["new"],0)
        self.assertEqual(outcome["excluded"]["missing_stable_identity"],1)

    def test_mismatching_cache_revision(self):
        data=fixture()
        data[3]["generated_at"]="2026-12-20T02:01:00Z"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["history_revision_mismatch_or_stale"],1)

    def test_counts_and_inputs_must_match(self):
        data=fixture();data[0]["all_matches"][0]["history_sample"]["home_team_matches"]+=1
        self.assertEqual(enroll(empty_state(),data)["excluded"]["historical_inputs_or_samples_disagree"],1)
        data=fixture();data[0]["all_matches"][0]["scanner_inputs"]["BTTS"]["attack_home"]+=1
        self.assertEqual(enroll(empty_state(),data)["excluded"]["historical_inputs_or_samples_disagree"],1)

    def test_same_day_source_result_and_known_target_rejected(self):
        data=fixture();games=data[2];games[-1]["date"]="2026-12-20"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["unmatched_or_ambiguous_league_archive"],1)
        data=fixture();data[2][-1]["id"]="new"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["fixture_already_in_archive"],1)

    def test_corrupted_candidate_is_rejected(self):
        data=fixture();state=empty_state();enroll(state,data)
        row=state["observations"][state_key("new","BTTS")]
        row["recent_poisson"]=0.01
        with self.assertRaises(ValueError):validate_state(state)

    def test_same_resolved_match_population(self):
        data=fixture();state=empty_state();details=enroll(state,data)
        data[1]["evaluations"].append({"match_id":"new","scanner":"BTTS","status":"settled",
            "kickoff_datetime_utc":"2026-12-20T12:00:00Z","settled_at":"2026-12-20T14:00:00Z",
            "final_score":{"home":1,"away":1}})
        result=report(state,data[1],NOW+timedelta(hours=5),details)
        self.assertEqual(result["decided"],1)
        self.assertTrue(all(m["evaluated"]==1 for m in result["models"].values()))


if __name__=="__main__":
    unittest.main()
