import unittest
from datetime import datetime, timezone
from contextual_team_goal import (
    CLAIMS, VERSION, assess_context, target_score, elo_batch, pilot, scan, settle_observations,
    fixtures_from_scanner_snapshot, eligible_groups, iso_timestamp,
)
from team_goal import Match, TeamGame, PILOT_LEAGUES

KO=iso_timestamp("2026-12-20T14:00:00Z")
NOW=iso_timestamp("2026-12-18T21:00:00Z")
LEAGUE=sorted(PILOT_LEAGUES)[0]


def context():
    values={"relative_level":"high","sporting_stakes":"title","urgency":"immediate",
            "stake_direction":"defend","opponent_fit":"compatible","competition_format":"regular_league"}
    return {"match_id":"m","team_id":"h","claims":{k:{"value":v,"observed_at":NOW.isoformat(),
            "source_url":"https://example.test/evidence","reason":"synthetic example, not genuine evidence"}
            for k,v in values.items()}}


def row(mid="m",day="2026-12-20",home="h",away="a",hg=0,ag=1):
    return dict(id=mid,date=day,status="finished",league_id=LEAGUE,season="2026/27",
                home_team_id=home,away_team_id=away,score_home=hg,score_away=ag)


class ContextTests(unittest.TestCase):
    def test_missing_is_unknown_and_documented_does_not_certify(self):
        self.assertEqual(assess_context(None,"m","h",KO,NOW)["status"],"incomplete")
        review=assess_context(context(),"m","h",KO,NOW)
        self.assertEqual(review["status"],"documented_review")
        self.assertFalse(review["source_contents_verified_by_engine"])

    def test_invalid_claims_are_not_accepted(self):
        for key in CLAIMS:
            review=context();review["claims"][key]["observed_at"]=KO.isoformat()
            result=assess_context(review,"m","h",KO,NOW)
            self.assertIn(key,result["missing"]);self.assertEqual(result["status"],"incomplete")
        r=context();r["claims"]["urgency"]["source_url"]="not a source"
        self.assertEqual(assess_context(r,"m","h",KO,NOW)["status"],"incomplete")

    def test_rejected_when_level_equal_or_no_urgency(self):
        for k,v in (("relative_level","low"),("urgency","not_immediate"),("competition_format","playoffs")):
            r=context();r["claims"][k]["value"]=v
            self.assertEqual(assess_context(r,"m","h",KO,NOW)["status"],"rejected")

    def test_review_is_bound_to_correct_target(self):
        self.assertEqual(assess_context(context(),"m","a",KO,NOW)["status"],"incomplete")

    def test_target_away_uses_away_attack_and_home_defence(self):
        target=[TeamGame(f"2026-10-{i:02}",i%2==0,2 if i%2 else 0,0) for i in range(1,11)]
        opponent=[TeamGame(f"2026-10-{i:02}",i%2==0,0,2 if i%2==0 else 0) for i in range(1,11)]
        prior=[Match(str(i),"2026-10-01",LEAGUE,"2026/27","x","y",0,1) for i in range(30)]
        result=target_score(target,opponent,prior,"away","2026-12-18")
        self.assertEqual(result["components"]["target_scores_at_venue"],1.0)
        self.assertEqual(result["components"]["opponent_concedes_at_venue"],1.0)
        self.assertTrue(result["passes_score"])
        with self.assertRaises(ValueError):
            target_score(target+[TeamGame("2026-12-18",False,1,1)],opponent,prior,"away","2026-12-18")

    def test_elo_update_is_symmetric_and_does_not_know_future(self):
        ratings={}
        m=Match("id","2026-11-01",LEAGUE,"2026/27","h","a",3,0)
        elo_batch(ratings,[m])
        self.assertGreater(ratings["h"],1500)
        self.assertAlmostEqual(ratings["h"]+ratings["a"],3000)

    def test_duplicate_conflict_quarantines_groups(self):
        a=row();b={**a,"league_id":sorted(PILOT_LEAGUES)[1]}
        groups,rejected=eligible_groups([a,b])
        self.assertEqual(groups,{})
        self.assertEqual(rejected["conflicting_duplicate_ids"],1)

    def test_prospective_invalid_or_duplicate_fixtures_excluded(self):
        f={"id":"m","status":"not_started","league_id":LEAGUE,"season":"2026/27",
           "home_team_id":"h","away_team_id":"a","time_utc":KO.isoformat()}
        result=scan([], [f,f,{**f,"id":"m2","time_utc":"2026-12-20"}],[],NOW)
        self.assertEqual(result["diagnostics"]["duplicate_fixture"],2)
        self.assertEqual(result["diagnostics"]["unverified_upcoming_fixture"],1)
        self.assertEqual(result["production_selections"],0)

    def test_bridge_requires_unique_name_identity(self):
        game=row("past","2026-12-17")
        game.update(league_name="L",home_team={"name":"Home"},away_team={"name":"Away"})
        snap={"generated_at":NOW.isoformat(),"all_matches":[{"match_id":"m","league":"L","home_team":"Home",
            "away_team":"Away","status":"not_started","kickoff_datetime_utc":KO.isoformat()}]}
        result,diag=fixtures_from_scanner_snapshot([game],snap,NOW)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["away_team_id"],"a")
        bad={**game,"id":"past2","away_team_id":"duplicate-name"}
        result,diag=fixtures_from_scanner_snapshot([game,bad],snap,NOW)
        self.assertEqual(result,[])
        self.assertEqual(diag["ambiguous_or_unmatched_identity"],1)

    def test_settlement_uses_correct_team_and_rejects_bad_identity(self):
        record={"match_id":"m","team_id":"a","opponent_id":"h","side":"away","league_id":LEAGUE,
                "season":"2026/27","kickoff_utc":KO.isoformat(),"observed_at":NOW.isoformat(),
                "model_version":VERSION,"score":80,"passes_score":True,"production_selection":False,
                "relative_level_proxy":True}
        later=iso_timestamp("2026-12-21T00:01:00Z")
        p=settle_observations({"observations":[record]},[row()],later)
        self.assertEqual(p["metrics"]["score_75_level_proxy"]["won"],1)
        wrong=settle_observations({"observations":[{**record,"team_id":"h"}]},[row()],later)
        self.assertEqual(wrong["counts"]["fixture_identity_or_date_conflict"],1)
        pending=settle_observations({"observations":[record]},[row()],NOW)
        self.assertEqual(pending["counts"]["pending_or_missing_final"],1)


if __name__=="__main__":
    unittest.main()
