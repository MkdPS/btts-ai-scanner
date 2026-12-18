import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import patch, Mock
from app.team_goal_evidence import table, build_evidence, exact_team
from app.team_goal_experiment import report, load_remote_report
from app.team_goal_research import VERSION, scan_new
from scripts.run_team_goal_experiment import execute, validated_archive
from test_team_goal_experiment import make_review, make_row, archive as final_archive

NOW=datetime(2026,12,18,23,tzinfo=timezone.utc)
SEED={"version":VERSION,"observed_at":"2026-12-18T10:00:00+00:00","observations":[]}
LID="l_4WFCIZ"
def history(n=1,at="2026-12-18T03:00:00+00:00"):
    return {"generated_at":at,"leagues":{LID:{"season":"2026/2027","matches_processed":n}}}
def match():
    return dict(id="old",match_id="old",date="2026-12-16",status="finished",league_id=LID,league_name="Premier League",
                season="2026/2027",home_team_id="a",away_team_id="b",home_team={"name":"A"},away_team={"name":"B"},score_home=1,score_away=0)
def row():
    return dict(make_row(),model_version=VERSION,league_id=LID,team_name="A",opponent_name="B")
def invoke(seed=SEED, previous=None, snapshot=None, now=NOW, new=None):
    if snapshot is None:snapshot={"status":"ok","source":"PitchAPI","generated_at":"2026-12-18T22:50:00+00:00","all_matches":[]}
    with patch("scripts.run_team_goal_experiment.scan_new",return_value=(new or [],{},{},{})):
        return execute(seed=seed,previous=previous,reviews=[],archive={"old":match()},history=history(),
                       snapshot=snapshot,pilot={},now=now,files={})

class AutomationTests(unittest.TestCase):
    def test_append_first_and_preserve_score(self):
        old=row()
        state,result=invoke(new=[old])
        self.assertEqual(len(state["observations"]),1)
        self.assertIsNone(old.get("automatic_evidence"))
        new=dict(old,score=99)
        st,r=invoke(previous=state,new=[new])
        self.assertEqual(st["observations"],[old])
        self.assertEqual(r["records"][0]["score"],80)
        self.assertEqual(r["production_selections"],0)

    def test_identity_change_quarantined(self):
        old=row()
        st,_=invoke(new=[old])
        changed=dict(old,kickoff_utc="2026-12-19T14:00:00+00:00")
        st,r=invoke(previous=st,new=[changed])
        self.assertTrue(r["records"][0]["source_conflict"])
        self.assertEqual(st["observations"],[old])

    def test_missing_seed_refuses_overwrite(self):
        original=row()
        with self.assertRaises(ValueError):
            invoke(seed=dict(SEED,observations=[original]),previous={"version":VERSION,"observations":[],"evidence":{}})

    def test_failed_snapshot_retains_old(self):
        st,_=invoke(new=[row()])
        st,r=invoke(previous=st,snapshot={"status":"error"})
        self.assertEqual(st["status"],"blocked")
        self.assertEqual(r["observations"],1)
        self.assertEqual(r["strict"]["n"],0)

    def test_stale_source_and_wrong_count(self):
        with self.assertRaises(ValueError):
            validated_archive({"old":match()},history(at="2026-12-15T00:00:00+00:00"),NOW)
        _,allowed=validated_archive({"old":match()},history(n=2),NOW)
        self.assertEqual(allowed,{})

    def test_no_evidence_after_kickoff(self):
        old=dict(row(),kickoff_utc="2026-12-18T21:00:00+00:00")
        state,result=invoke(seed=dict(SEED,observations=[old]))
        self.assertEqual(state["evidence"],{})
        self.assertEqual(result["records"][0]["automatic_evidence"],None)

    def test_real_scan_rejects_stale_snapshot(self):
        with self.assertRaises(ValueError):
            scan_new([match()],{"generated_at":"2026-12-18T17:00:00+00:00","all_matches":[]},NOW)

    def test_complete_table_and_tie_ranges(self):
        names=["A","B","C","D"]
        data={"matches":[{"team1":h,"team2":a,"date":"2026-05-01","score":{"ft":[0,0]}} for h in names for a in names if h!=a]}
        tab=table(data,"2026-12-18",complete=True)
        self.assertEqual(tab[0]["A"]["rank_min"],1)
        self.assertEqual(tab[0]["A"]["rank_max"],4)
        self.assertIsNone(table({"matches":data["matches"][:-1]},"2026-12-18",complete=True))
        self.assertIsNone(table({"matches":data["matches"]+[data["matches"][0]]},"2026-12-18"))

    def test_current_fixture_conflict_even_if_scores_missing(self):
        data={"matches":[{"team1":"A","team2":"B","date":"2026-12-20"},
                         {"team1":"C","team2":"D","date":"2026-12-16"}]}
        e=build_evidence(row(),{"2026-27/en.1.json":data},[match()],"2026-12-18")
        self.assertEqual(e["status"],"conflict")
        self.assertEqual(e["local_table"]["target"]["points"],3)

    def test_exact_identity_no_fuzzy(self):
        self.assertIsNone(exact_team("Man U",["Manchester United FC"],"en.1"))
        self.assertEqual(exact_team("Arsenal",["Arsenal FC"],"en.1"),"Arsenal FC")

    def test_conflict_blocks_even_documented_review(self):
        old=dict(row(),automatic_evidence={"status":"conflict","checked_at":"2026-12-18T12:00:00+00:00"})
        r=report(dict(SEED,observations=[old]),[make_review()],{}, {},NOW)
        self.assertEqual(r["strict"]["n"],0)
        self.assertEqual(r["source_conflicts"],1)
        self.assertEqual(r["groups"]["home_defend"]["documented_direction_n"],1)
        self.assertEqual(r["groups"]["home_defend"]["validation_rate_pct"],0)

    def test_no_postmatch_automatic_evidence(self):
        old=dict(row(),automatic_evidence={"status":"conflict","checked_at":"2026-12-20T12:00:00+00:00"})
        r=report(dict(SEED,observations=[old]),[],{}, {},datetime(2026,12,22,tzinfo=timezone.utc))
        self.assertEqual(r["source_conflicts"],0)
        self.assertIsNone(r["records"][0]["automatic_evidence"])

    def test_uncertainty_and_separate_counts(self):
        r=report(dict(SEED,observations=[row()]),[make_review()],{}, {},NOW)
        self.assertEqual(r["groups"]["home_defend"]["n"],1)
        self.assertEqual(r["groups"]["away_gain"]["n"],0)
        self.assertIsNone(r["groups"]["home_defend"]["wilson_95_nominal_pct"])
        self.assertEqual(r["groups"]["home_defend"]["sample_status"],"exploratory")
