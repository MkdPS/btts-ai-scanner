import copy
import unittest
from datetime import datetime,date,timedelta,timezone

from app.historical_stats import build_team_history,btts_inputs
from app.engine import btts_probability
from experiments.model_validation.ldem_research import factual_checklist,review_context
from experiments.model_validation.ldem_shadow import capture,empty_state,report,validate_state
from experiments.model_validation.recency_shadow import samples

NOW=datetime(2026,12,20,10,tzinfo=timezone.utc)
# The away side (a) never wins and concedes on trips. Home (h) scores >=7/5.
def fixture():
    games=[]
    for i in range(40):
        home,away=("h","a") if i%2 else ("a","h")
        games.append({"id":f"old-{i}","league_id":"l_3hvsne","season":"2026/2027","source_catalogue":"PitchAPI /leagues","country":"GER","status":"finished",
            "date":(date(2026,10,1)+timedelta(days=i)).isoformat(),"home_team_id":home,"away_team_id":away,
            "score_home":2 if home=="h" else 1,"score_away":1 if home=="h" else 2})
    hist=build_team_history(games,{})
    history_time="2026-12-20T02:00:00Z"
    cache={"generated_at":history_time,"leagues":{"l_3hvsne":dict(hist,league_id="l_3hvsne",season="2026/2027")}}
    h,a=hist["teams"]["h"],hist["teams"]["a"]
    inp=btts_inputs(h,a,hist["league_average_goals_per_team_match"]);score=btts_probability(**inp)
    scan={"status":"ok","scan_started_at":"2026-12-20T09:55:00Z","generated_at":"2026-12-20T09:56:00Z","history_generated_at":history_time,"all_matches":[{
        "match_id":"new","date_missing_from_provider":False,"status":"not_started","kickoff_datetime_utc":"2026-12-20T12:00:00Z",
        "research_identity":{"league_id":"l_3hvsne","season":"2026/2027","home_team_id":"h","away_team_id":"a"},
        "history_sample":samples(h,a),"scanner_inputs":{"BTTS":inp},"scanners":{"BTTS":{"score":score,"selected":score>=75,"threshold":75,
        "model_version":"btts-poisson-venue-v1","observed_at":"2026-12-20T09:55:30Z"}}}]}
    return scan,{"evaluations":[],"selections":[]},games,cache

def enroll(state,data,reviews=None,now=NOW):
    return capture(state,*data,{"reviews":reviews or {}},"b"*40,"a"*40,now)

def documented(row,direction,when):
    # Synthetic test only; never included in the live review registry.
    s="https://example.com/evidence"
    def claim(value,facts):return {"value":value,"facts":facts,"checked_at":when.isoformat(),"source_url":s,"reason":"Synthetic source format for regression test."}
    return {"match_id":row["match_id"],"research_identity":row["research_identity"],"kickoff_datetime_utc":row["kickoff_datetime_utc"],
        "reviewed_at":when.isoformat(),"reviewer":"synthetic-test","claims":{
        "favorite_structural_top":claim("top2",{"completed_seasons":[{"season_start":y,"rank":2,"team_count":20,"source_url":s} for y in (2023,2024,2025)]}),
        "relative_strength":claim("away_superior",{"market_values":{"away":20e6,"home":10e6,"currency":"EUR","as_of":when.isoformat(),"source_url":s}}),
        "important_stakes":claim(direction,{"type":"qualification","position":4,"points_gap":2}),
        "immediate_stakes":claim("immediate",{"round_consequence":True}),
        "favorite_scoring_capacity":claim("documented",{"team_id":"a"}),
        "outsider_offensive_behaviour":claim("documented",{"team_id":"h","metrics":[{"metric":"shots","sample_matches":2,"average":12},{"metric":"corners","sample_matches":2,"average":5}]}),
        "outsider_goal_distribution":claim("documented",{"scoring_matches":5})}}

class LdemTests(unittest.TestCase):
    def test_strict_facts_and_reverse_not_favorite_by_default(self):
        games=fixture()[2]
        facts=factual_checklist(games,"h","a","2026-12-20")
        self.assertTrue(facts["passes"])
        self.assertFalse(factual_checklist(games,"a","h","2026-12-20")["passes"])
        with self.assertRaises(ValueError):factual_checklist(games,"h","a","2026-10-10")
        self.assertIsNone(factual_checklist(games[:4],"h","a","2026-12-20"))

    def test_factual_observation_never_strict_without_review(self):
        data=fixture();state=empty_state();summary=enroll(state,data)
        self.assertEqual(summary["new"],1)
        original=copy.deepcopy(state)
        self.assertEqual(enroll(state,data)["new"],0);self.assertEqual(original,state)
        out=report(state,data[1],NOW,summary)
        self.assertEqual(out["context_missing"],1)
        self.assertEqual(out["models"]["observable_checklist_only"]["total_signals"],1)
        self.assertEqual(out["models"]["strict_ldem_reviewed"]["total_signals"],0)

    def test_both_stake_directions_missing_claim_and_late_review(self):
        data=fixture();state=empty_state();enroll(state,data)
        row=next(iter(state["observations"].values()))
        when=NOW+timedelta(minutes=1)
        for direction in ("gain","defend"):
            good=documented(row,direction,when)
            admitted=review_context(row,good,when)
            self.assertEqual(admitted["direction"],direction)
            bad=copy.deepcopy(good);bad["claims"].pop("outsider_offensive_behaviour")
            self.assertIsNone(review_context(row,bad,when))
            self.assertIsNone(review_context(row,good,NOW+timedelta(hours=2)))
            bad=copy.deepcopy(good);bad["match_id"]="different"
            self.assertIsNone(review_context(row,bad,when))
        self.assertEqual(enroll(state,data,{"new":documented(row,"gain",when)},when)["new_context"],1)
        self.assertEqual(report(state,data[1],when,{})["models"]["strict_ldem_reviewed"]["total_signals"],1)
        validate_state(state)

    def test_exact_input_match_and_no_retrospective_enrollment(self):
        data=fixture();data[0]["all_matches"][0]["history_sample"]["home_team_matches"]+=1
        self.assertEqual(enroll(empty_state(),data)["excluded"]["inputs_or_samples_disagree"],1)
        data=fixture();data[2][-1]["date"]="2026-12-20"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["archive_mismatch_or_ambiguous_league"],1)

    def test_outcome_separate_and_settled_only(self):
        data=fixture();state=empty_state();summary=enroll(state,data)
        data[1]["evaluations"].append({"match_id":"new","scanner":"BTTS","status":"settled",
            "kickoff_datetime_utc":"2026-12-20T12:00:00Z","settled_at":"2026-12-20T14:00:00Z","final_score":{"home":1,"away":1}})
        result=report(state,data[1],NOW+timedelta(hours=5),summary)
        self.assertEqual(result["decided"],1)
        self.assertEqual(result["models"]["observable_checklist_only"]["won"],1)
        self.assertIsNone(result["models"]["strict_ldem_reviewed"]["hit_rate"])

if __name__=="__main__":unittest.main()
