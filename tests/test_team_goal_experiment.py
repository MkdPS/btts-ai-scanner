import copy
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from app.team_goal_experiment import CRITERIA, report

NOW=datetime(2026,12,22,tzinfo=timezone.utc)
OBS="2026-12-18T10:00:00+00:00"
REVIEW="2026-12-18T11:00:00+00:00"
KICK="2026-12-19T13:00:00+00:00"
SRC="https://example.com/evidence"

def make_row(side="home"):
    return dict(match_id="fixture",team_id="a",opponent_id="b",side=side,league_id="l",
                season="2026/2027",kickoff_utc=KICK,observed_at=OBS,model_version="v2",
                score=80,passes_score=True,relative_level_proxy=True,production_selection=False)

def make_review(direction="defend"):
    rank=dict(rank=3,team_count=20,division="L1",played=15,points=30)
    def c(v,f=None):
        return dict(value=v,reason="Evidence",source_url=SRC,checked_at=REVIEW,facts=f or {})
    return dict(match_id="fixture",team_id="a",reviewer="Reviewer",reviewed_at=REVIEW,claims={
        "fixture":c("confirmed",dict(kickoff_utc=KICK)),
        "competition_format":c("regular_league"),
        "three_completed_seasons":c("documented",dict(seasons=[dict(season=f"{y}/{y+1}",target=rank,opponent=rank,source_url=SRC) for y in range(2023,2026)])),
        "market_values":c("documented",dict(target=20,opponent=10,currency="EUR",as_of=OBS)),
        "current_level":c("documented",dict(target=rank,opponent=rank,as_of=OBS)),
        "relative_level":c("target_superior"),"sporting_stakes":c("promotion"),
        "urgency":c("immediate",dict(round_consequence=True)),
        "stake_direction":c(direction),"opponent_fit":c("compatible"),
    })

def make_report(rows, reviews, archive=None, now=NOW):
    return report(dict(version="v2",observed_at=OBS,observations=rows),reviews,archive or {},{},now)

def archive():
    return dict(fixture=dict(match_id="fixture",status="finished",league_id="l",season="2026/2027",date="2026-12-19",home_team_id="a",away_team_id="b",score_home=1,score_away=0))

class TeamGoalTests(unittest.TestCase):
    def test_all_criteria_mandatory(self):
        for key in CRITERIA:
            with self.subTest(key=key):
                review=make_review()
                del review["claims"][key]
                r=make_report([make_row()],[review])
                self.assertEqual(r["strict"]["n"],0)
                self.assertIn(key,r["records"][0]["missing_criteria"])

    def test_complete_research_and_archive(self):
        r=make_report([make_row()],[make_review()],archive())
        self.assertEqual(r["strict"]["won"],1)
        self.assertEqual(r["groups"]["home_defend"]["n"],1)
        self.assertEqual(r["groups"]["away_gain"]["rate_pct"],None)
        self.assertEqual(r["production_selections"],0)

    def test_away_conquer_separate(self):
        row=make_row("away")
        r=make_report([row],[make_review("gain")])
        self.assertEqual(r["groups"]["away_gain"]["pending"],1)
        self.assertEqual(r["groups"]["home_gain"]["n"],0)

    def test_after_kickoff_and_bad_links_do_not_validate(self):
        for mut in ("reviewed_at","source_url","checked_at"):
            rev=make_review()
            if mut=="reviewed_at":rev[mut]="2026-12-20T13:00:00+00:00"
            elif mut=="source_url":rev["claims"]["market_values"][mut]="http://example.com"
            else:rev["claims"]["urgency"][mut]="2026-12-20T13:00:00+00:00"
            self.assertEqual(make_report([make_row()],[rev])["strict"]["n"],0)

    def test_missing_current_season_or_value_rejects(self):
        rev=make_review()
        rev["claims"]["three_completed_seasons"]["facts"]["seasons"][0]["season"]="2026/2027"
        rev["claims"]["market_values"]["facts"]["target"]=None
        r=make_report([make_row()],[rev])
        self.assertEqual(r["strict"]["n"],0)

    def test_no_settlement_on_wrong_identity_or_same_day(self):
        a=archive();a["fixture"]["away_team_id"]="wrong"
        self.assertEqual(make_report([make_row()],[make_review()],a)["strict"]["pending"],1)
        same_day=datetime(2026,12,19,23,tzinfo=timezone.utc)
        self.assertEqual(make_report([make_row()],[make_review()],archive(),same_day)["strict"]["pending"],1)

    def test_duplicate_observation_or_review_blocks(self):
        self.assertEqual(make_report([make_row(),make_row()],[])["observations"],0)
        self.assertEqual(make_report([make_row()],[make_review(),make_review()])["strict"]["n"],0)

    def test_below_threshold_not_validated(self):
        row=make_row();row.update(score=74,passes_score=False)
        self.assertEqual(make_report([row],[make_review()])["strict"]["n"],0)

    def test_frozen_real_cohort(self):
        path=Path("data/team_goal_experiment")
        read=lambda name:json.loads((path/name).read_text())
        r=report(read("cohort_2026-12-18.json"),read("context_reviews.json"),{},read("pilot.json"),NOW)
        self.assertEqual((r["observations"],r["score_signals"]["n"],r["priority"]["n"],r["fixture_confirmations"],r["strict"]["n"]),(212,107,6,4,0))
        self.assertEqual(r["strict"]["rate_pct"],None)

    def test_dashboard_experiment_separate(self):
        text=Path("app/dashboard.html").read_text()
        self.assertIn('data-view="teamgoal"',text)
        self.assertIn('/api/experimental/team-goal',text)
        self.assertIn('id="teamGoalView"',text)
        self.assertNotIn('.innerHTML',text)
