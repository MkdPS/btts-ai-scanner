import unittest
from datetime import datetime, timezone, timedelta
from app.historical_stats import build_team_history
from experiments.academy.worklist_v3 import build


class WorklistTests(unittest.TestCase):
    def setUp(self):
        league = "l_4WFCIZ"
        self.now = datetime(2026,12,20,12,tzinfo=timezone.utc)
        self.scope = {"rows": [{"provider_id":league,"division":1,"status":"provider_candidate_with_matches"}]}
        self.archive = []
        for i in range(1,11):
            for j, t in enumerate(("H","A","Z")):
                home, away = (t, "X"+t) if i%2==0 else ("X"+t,t)
                g,b = (1,1) if t=="A" and i==10 else (2,1)
                self.archive.append(dict(id=f"{i}-{j}", date=f"2026-12-{i:02}", status="finished",
                    league_id=league, season="2026/2027", source_catalogue="PitchAPI /leagues",country="ENG",
                    home_team_id=home, away_team_id=away, score_home=g if home==t else b,
                    score_away=b if home==t else g))
        stamp=(self.now-timedelta(minutes=2)).isoformat()
        teams=build_team_history(self.archive,{})["teams"]
        self.cache={"generated_at":stamp,"leagues":{league:{"league_id":league,"season":"2026/2027",
            "matches_processed":30,"teams":teams}}}
        self.scan=dict(status="ok",scan_started_at=stamp,generated_at=stamp,history_generated_at=stamp,
            all_matches=[dict(match_id="fixture",status="not_started",date_missing_from_provider=False,
                kickoff_datetime_utc=(self.now+timedelta(days=1)).isoformat(), research_identity=dict(
                    league_id=league, season="2026/2027",home_team_id="H",away_team_id="A"),
                history_sample=dict(home_team_matches=10, away_team_matches=10,home_venue_matches=5,away_venue_matches=5))])
    def result(self):
        return build(self.scan,self.archive,self.cache,self.scope,self.now)
    def test_no_legacy_scores_required_and_not_selections(self):
        r=self.result()
        self.assertEqual(r["status"],"fresh")
        self.assertEqual(r["counts"]["team_goal_D1"],1)
        self.assertEqual(r["counts"]["ldem_D1"],1)
        self.assertEqual(r["production_selections"],0)
        self.assertTrue(all(x["status"]=="factual_pass_context_not_certified" for x in r["rows"]))
    def test_exclusion_and_revision_mismatch(self):
        self.scope["rows"][0]["status"]="excluded_by_user"
        self.assertEqual(self.result()["rows"],[])
        self.cache["generated_at"]="2026-12-19T12:00:00+00:00"
        self.assertEqual(self.result()["status"],"unavailable")
    def test_no_history_sample_no_candidate(self):
        self.scan["all_matches"][0]["history_sample"]={}
        self.assertEqual(self.result()["rows"],[])
    def test_duplicate_fixture_no_candidate(self):
        self.scan["all_matches"]*=2
        self.assertEqual(self.result()["rows"],[])
