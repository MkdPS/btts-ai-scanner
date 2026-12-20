import copy
import unittest
from datetime import datetime,timedelta,timezone
from test_ldem_research import fixture
from app.historical_stats import build_team_history,btts_inputs
from app.engine import btts_probability
from experiments.model_validation.recency_shadow import samples
from experiments.academy.prospective import empty_state,capture,report,validate

NOW=datetime(2026,12,21,10,tzinfo=timezone.utc)

def inputs(at_home=True, league="l_1Isor4"):
    scan,ledger,games,cache=fixture()
    for g in games:g["league_id"]=league
    scan["all_matches"][0]["research_identity"]["league_id"]=league
    if at_home:games=games[:-1]
    hist=build_team_history(games,{})
    history_time="2026-12-21T02:00:00Z"
    cache={"generated_at":history_time,"leagues":{league:dict(hist,league_id=league,season="2026/2027")}}
    h,a=hist["teams"]["h"],hist["teams"]["a"]
    inp=btts_inputs(h,a,hist["league_average_goals_per_team_match"]);score=btts_probability(**inp)
    scan.update(scan_started_at="2026-12-21T09:55:00Z",generated_at="2026-12-21T09:56:00Z",history_generated_at=history_time)
    raw=scan["all_matches"][0];raw.update(kickoff_datetime_utc="2026-12-21T12:00:00Z",history_sample=samples(h,a),scanner_inputs={"BTTS":inp},home_team="H",away_team="A",league="L")
    raw["scanners"]["BTTS"].update(score=score,selected=score>=75,observed_at="2026-12-21T09:55:30Z")
    return scan,ledger,games,cache

def enroll(state,data,reviews=None,now=NOW):
    return capture(state,*data,{"reviews":reviews or {}},"b"*40,"a"*40,now)

def source_review(row):
    e=dict(source_url="https://example.org/evidence",reason="synthetic test only",
           reviewer="test",published_date="2026-12-20")
    idn=row["research_identity"]
    seasonal=[dict(e,team="a",league=idn["league_id"],season=y,level="TOP2",
                  completed_season=True,budget_evidence=e,ambition_evidence=e) for y in range(2021,2026)]
    claims=[]
    for criterion in ("relative_strength","stake","favorite_scoring_capacity","outsider_offensive_behaviour","outsider_goal_distribution"):
        claims.append(dict(e,league=idn["league_id"],day="2026-12-21",home="h",away="a",
                 team="h" if criterion.startswith("outsider") else "a",criterion=criterion,
                 outcome_blinded=True,decision=True,kind="champions_league",direction="defend",concrete_consequence=True))
    return dict(match_id=row["match_id"],research_identity=idn,kickoff_datetime_utc=row["kickoff_datetime_utc"],
                reviewed_at=NOW.isoformat(),seasonal=seasonal,claims=claims)

class ProspectiveV2Tests(unittest.TestCase):
    def test_corrected_admission_no_backfill_no_auto_strict(self):
        for venue in (True,False):
            state=empty_state();data=inputs(venue)
            summary=enroll(state,data)
            self.assertEqual(summary["new"],1)
            row=next(iter(state["observations"].values()))
            self.assertEqual(row["factual_pass"],venue)
            self.assertIsNone(row["context"])
            self.assertEqual(enroll(state,data)["new"],0)
            r=report(state,data[1],NOW,summary)
            self.assertEqual(r["factual"]["total"],int(venue))
            self.assertEqual(r["strict"]["total"],0)
        state=empty_state();self.assertEqual(enroll(state,inputs(),now=NOW-timedelta(days=1))["new"],0)

    def test_same_day_only_context_five_seasons_and_settlement(self):
        data=inputs();state=empty_state()
        enroll(state,data)
        row=next(iter(state["observations"].values()))["source"]
        rev=source_review(row)
        bad=copy.deepcopy(rev);bad["seasonal"].pop()
        self.assertEqual(enroll(state,data,{"new":bad})["new_context"],0)
        self.assertEqual(enroll(state,data,{"new":rev})["new_context"],1)
        validate(state)
        data[1]["evaluations"].append({"match_id":"new","scanner":"BTTS","status":"settled",
            "kickoff_datetime_utc":"2026-12-21T12:00:00Z","settled_at":"2026-12-21T14:00:00Z","final_score":{"home":1,"away":1}})
        result=report(state,data[1],NOW+timedelta(hours=5),{})
        self.assertEqual(result["factual"]["won"],1)
        self.assertEqual(result["strict"]["won"],1)

    def test_future_day_and_stale_history_excluded(self):
        data=inputs();data[0]["all_matches"][0]["kickoff_datetime_utc"]="2026-12-22T12:00:00Z"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["not_same_utc_day_or_history_not_today"],1)
        data=inputs();data[0]["history_generated_at"]=data[3]["generated_at"]="2026-12-20T02:00:00Z"
        self.assertEqual(enroll(empty_state(),data)["excluded"]["not_same_utc_day_or_history_not_today"],1)

    def test_queue_is_not_prospective_selection_and_not_stale(self):
        data=inputs();data[0]['all_matches'][0]['kickoff_datetime_utc']='2026-12-22T12:00:00Z'
        state=empty_state();summary=enroll(state,data)
        q=summary['review_queue'];self.assertEqual(q['status'],'fresh')
        self.assertEqual(len(q['rows']),1)
        self.assertEqual(q['rows'][0]['status'],'needs_context_and_recheck')
        self.assertEqual(state['observations'],{})
        r=report(state,data[1],NOW,summary)
        self.assertEqual(r['strict']['total'],0)
        self.assertEqual(r['review_queue'],q)
        # Venue correction applies to the preparation queue as well.
        data=inputs(False);data[0]['all_matches'][0]['kickoff_datetime_utc']='2026-12-22T12:00:00Z'
        self.assertEqual(enroll(empty_state(),data)['review_queue']['rows'],[])
        data=inputs();data[0]['all_matches'][0]['kickoff_datetime_utc']='2026-12-29T12:00:00Z'
        self.assertEqual(enroll(empty_state(),data)['review_queue']['rows'],[])
        data=inputs();data[0]['history_generated_at']=data[3]['generated_at']='2026-12-20T02:00:00Z'
        self.assertEqual(enroll(empty_state(),data)['review_queue']['status'],'unavailable')

    def test_documented_contradiction_cannot_be_contextually_admitted(self):
        from unittest.mock import patch
        data=inputs();state=empty_state();enroll(state,data)
        row=next(iter(state['observations'].values()))['source'];rev=source_review(row)
        with patch('experiments.academy.prospective.negative_top_evidence',return_value={'status':'documented_non_top12'}):
            summary=enroll(state,data,{'new':rev})
        self.assertEqual(summary['new_context'],0)
        self.assertEqual(summary['review_queue']['rows'],[])
        self.assertEqual(len(summary['review_queue']['documented_exclusions']),1)

    def test_held_fixture_cannot_freeze_or_admit(self):
        from unittest.mock import patch
        data=inputs();state=empty_state()
        with patch('experiments.academy.prospective.fixture_hold',return_value={'status':'postponed','note':'synthetic hold'}):
            summary=enroll(state,data)
        self.assertEqual(state['observations'],{})
        self.assertEqual(summary['excluded']['official_fixture_hold'],1)
        self.assertEqual(len(summary['review_queue']['fixture_holds']),1)
        self.assertEqual(summary['review_queue']['rows'],[])
        self.assertEqual(report(state,data[1],NOW,summary)['strict']['total'],0)

    def test_lower_tier_no_strict_conversion(self):
        data=inputs(league='l_4DWyTT');state=empty_state();summary=enroll(state,data)
        self.assertEqual(len(summary['review_queue']['division_pending']),1)
        self.assertEqual(summary['review_queue']['rows'],[])
        row=next(iter(state['observations'].values()))['source']
        self.assertEqual(enroll(state,data,{'new':source_review(row)})['new_context'],0)
        self.assertEqual(report(state,data[1],NOW,summary)['strict']['total'],0)
