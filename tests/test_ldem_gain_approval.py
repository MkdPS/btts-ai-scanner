"""Prospective Jan 1 approval, without changing historical or factual gates."""
import copy
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from experiments.academy import admission_v3, context_v3, stake_gap_precheck
from experiments.academy import stake_calendar_priorities, automation_status_v3
from experiments.academy.protocol_v3 import ldem_facts
from experiments.team_goal_a.backtest import Match

NOW=datetime(2027,1,1,12,tzinfo=timezone.utc)
LEAGUE="l_4WFCIZ"
SOURCE="https://www.premierleague.com/"
POINTS={"first":50,"second":41,"favorite":40,"outsider":39,"fifth":25,"sixth":20}
PROTOCOL=admission_v3.PROTOCOL


def evidence(now=NOW, boundaries=None):
    kick=(now+timedelta(hours=4)).isoformat()
    ident=dict(league_id=LEAGUE,season="2026/2027",home_team_id="outsider",away_team_id="favorite")
    row=dict(match_id="fixture",method="ldem",side="away",division=1,league="Test",
             home_team="Outsider",away_team="Favorite",kickoff_datetime_utc=kick,
             research_identity=ident,context_roster_ids=list(POINTS),structural_admission=True,
             flags=dict.fromkeys(admission_v3.FACTS["ldem"],True),missing=["stake"])
    cards=[dict(match_id=i,home_team_id=h,away_team_id=a,kickoff_datetime_utc=kick,
                round_id="r",status="not_started") for i,h,a in (
                ("fixture","outsider","favorite"),("second_match","first","second"),("other","fifth","sixth"))]
    snapshot=dict(league_id=LEAGUE,season="2026/2027",division=1,as_of=now.isoformat(),
                table_source=SOURCE,calendar_source=SOURCE,rules_source=SOURCE,verified=True,round_id="r",
                standings=[dict(team_id=t,rank=i,points=p,played=24) for i,(t,p) in enumerate(POINTS.items(),1)],
                fixtures=cards,boundaries=boundaries or [dict(rank=2,kind="champions_league")])
    row["official_context_snapshot"]=snapshot
    review={v:row[v] for v in ("match_id","method","side","division","research_identity","kickoff_datetime_utc","flags")}
    review.update(protocol=PROTOCOL,reviewed_at=now.isoformat(),claims=[])
    return row,snapshot,review


class LDEMGainApprovalTests(unittest.TestCase):
    def test_gain_approved_only_from_jan1_and_targeted_calendar(self):
        for now,expected in ((NOW-timedelta(days=1),None),(NOW,True)):
            row,snap,review=evidence(now)
            result=context_v3.official_context(row,snap,now)
            self.assertTrue(result["fixture"])
            self.assertIs(result["stake"],expected)
            if expected:self.assertEqual(result["evidence"]["direction"],"gain")
        row,snap,_=evidence()
        snap.update(calendar_mode="targeted",completed_match_reconciled=True)
        snap["fixtures"]=[f for f in snap["fixtures"] if f["match_id"]!="second_match"]
        result=context_v3.official_context(row,snap,NOW)
        self.assertIsNone(result["stake"])
        self.assertEqual(result["stake_diagnostic"]["status"],"missing_direct_competitor_fixtures")

    def test_defence_primary_if_both_proven(self):
        row,snap,_=evidence(boundaries=[dict(rank=2,kind="champions_league"),dict(rank=3,kind="champions_league")])
        r=context_v3.official_context(row,snap,NOW)
        self.assertTrue(r["stake"])
        self.assertEqual(r["evidence"]["direction"],"defend")
        self.assertEqual({x["direction"] for x in r["verified_stakes"]},{"defend","gain"})

    def test_gain_gap_and_calendar_are_research_only(self):
        row,snap,_=evidence()
        table=(snap["standings"],dict(division=1,boundaries=snap["boundaries"],rules_source=SOURCE,rules_basis="test"),{})
        ev=stake_gap_precheck.gap_evidence(row,table,NOW)
        self.assertEqual(ev["status"],"potential_gap_calendar_required")
        self.assertFalse(ev["admission_use"])
        self.assertFalse(ev["stake_verified"])
        self.assertEqual(ev["reviewed_boundaries"][0]["direction"],"gain")
        row["stake_gap_precheck"]=ev
        result=stake_calendar_priorities.build([row,copy.deepcopy(row)],NOW)
        self.assertEqual(result["unique_fixtures"],1)
        self.assertEqual(result["counts"]["calendar_priority_dossiers"],1)
        self.assertFalse(result["admission_use"])

    def test_no_admission_if_other_facts_fail_and_freeze_direction(self):
        row,snap,review=evidence()
        with patch.object(admission_v3,"disparity",return_value={"decision":True}),\
             patch.object(admission_v3,"evaluate_qualitative",return_value={"outsider_offensive_behaviour":{"decision":True}}):
            self.assertTrue(admission_v3.decide(row,review,NOW))
            self.assertEqual(admission_v3.admitted_stake_direction(row,review,NOW),"gain")
            state=admission_v3.empty()
            work=dict(protocol="academy-v3",status="fresh",updated_at=NOW.isoformat(),
                      scan_generated_at=NOW.isoformat(),history_generated_at=NOW.isoformat(),rows=[row])
            reviews=dict(protocol=PROTOCOL,reviews={admission_v3.key(row):review})
            first=admission_v3.build(state,work,reviews,[],NOW)
            self.assertEqual(first["rows"][0]["stake_direction"],"gain")
            second=admission_v3.build(state,work,reviews,[],NOW)
            self.assertEqual(len(second["rows"]),1)
            blocked=copy.deepcopy(row)
            blocked["flags"]["favorite_conceded_two_away"]=False
            blocked_review=copy.deepcopy(review)
            blocked_review["flags"]=blocked["flags"]
            self.assertFalse(admission_v3.decide(blocked,blocked_review,NOW))
            blocked["side"]="home"
            blocked_review["side"]="home"
            self.assertFalse(admission_v3.decide(blocked,blocked_review,NOW))

    def test_manual_gain_same_contract_and_explicit_rejection(self):
        row,snap,review=evidence()
        claim=dict(league=LEAGUE,day="2027-01-01",home="outsider",away="favorite",team="favorite",
                   criterion="stake",source_url=SOURCE,published_date="2026-12-31",reviewer="test",
                   reason="fixture scenario test",outcome_blinded=True,decision=True,urgent=True,
                   concrete_consequence=True,direction="gain",kind="champions_league")
        review["claims"]=[claim]
        with patch.object(admission_v3,"disparity",return_value={"decision":True}),\
             patch.object(admission_v3,"evaluate_qualitative",return_value={"outsider_offensive_behaviour":{"decision":True}}):
            self.assertTrue(admission_v3.decide(row,review,NOW))
            self.assertEqual(admission_v3.admitted_stake_direction(row,review,NOW),"gain")
            claim["decision"]=False
            self.assertFalse(admission_v3.decide(row,review,NOW))

    def test_separate_direction_statistics_without_duplicate(self):
        rows=[dict(method="ldem",division=1,stake_direction="gain",outcome=True),
              dict(method="ldem",division=1,stake_direction="defend",outcome=False),
              dict(method="ldem",division=1,outcome=None)]
        result=automation_status_v3.performance(rows)
        groups=[x for x in result["ldem_stake_cohorts"] if x["division"]==1]
        self.assertEqual(sum(v["observed"] for v in groups),3)
        self.assertEqual({v["stake_direction"]:v["observed"] for v in groups},{"gain":1,"defend":1,"unknown":1})
        self.assertEqual(result["cohorts"][2]["observed"],3)
