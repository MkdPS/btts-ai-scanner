import copy
import unittest
from datetime import datetime,timezone
from experiments.academy.admission_v3 import PROTOCOL,FACTS,build,empty,decide,key,review_stage
from app.focus_report import v3_view
from experiments.academy.structural_dossiers_v3 import load,dossier

NOW=datetime(2026,12,27,12,tzinfo=timezone.utc)

class AdmissionV3Tests(unittest.TestCase):
    def setUp(self):
        idt=dict(league_id="L",season="2026/2027",home_team_id="H",away_team_id="A")
        kick="2026-12-27T18:00:00+00:00"
        self.row=dict(match_id="m",league="League",home_team="Home",away_team="Away",side="away",
                      method="ldem",division=1,research_identity=idt,kickoff_datetime_utc=kick,
                      flags=dict.fromkeys(FACTS["ldem"],True),structural_admission=True,missing=[])
        evidence=dict(source_url="https://example.org/verified",published_date="2026-12-26",reviewer="reviewer",reason="documented context")
        self.review={k:self.row[k] for k in ("match_id","method","side","division","research_identity","kickoff_datetime_utc","flags")}
        self.review.update(protocol=PROTOCOL,reviewed_at=NOW.isoformat(),
            fixture_evidence=evidence|dict(confirmed=True,competition_type="league",division=1,research_identity=idt,kickoff_datetime_utc=kick),
            claims=[evidence|dict(league="L",day="2026-12-27",home="H",away="A",team=team,criterion=c,outcome_blinded=True,decision=True)
                    for c,team in (("relative_strength","A"),("stake","A"),("outsider_offensive_behaviour","H"))])
        self.review["claims"][1].update(direction="defend",kind="title",concrete_consequence=True,urgent=True)
        self.work=dict(protocol="academy-v3",status="fresh",updated_at=NOW.isoformat(),scan_generated_at=NOW.isoformat(),history_generated_at=NOW.isoformat(),rows=[self.row],counts={})
        self.reviews={"protocol":PROTOCOL,"reviews":{key(self.row):self.review}}

    def test_expert_path_never_allows_manual_disparity_override(self):
        row=copy.deepcopy(self.row)
        row["structural_admission_basis"]="expert_with_five_season_evidence"
        # Even a complete manual context review cannot replace missing actual
        # five-season comparisons for this alternate category path.
        self.assertFalse(decide(row,self.review,NOW))

    def test_strict_context_and_optional_non_gate(self):
        self.row["complementary"]=None
        self.assertTrue(decide(self.row,self.review,NOW))
        for c in range(3):
            r=copy.deepcopy(self.review); del r["claims"][c]
            self.assertFalse(decide(self.row,r,NOW))
        r=copy.deepcopy(self.review);r["claims"][1]["direction"]="gain"
        self.assertFalse(decide(self.row,r,NOW))
        r=copy.deepcopy(self.review);r["fixture_evidence"]["competition_type"]="cup"
        self.assertFalse(decide(self.row,r,NOW))
        self.row["structural_admission"]=False
        self.assertFalse(decide(self.row,self.review,NOW))

    def test_freeze_and_draw_outcome_without_legacy(self):
        state=empty();report=build(state,self.work,self.reviews,[],NOW)
        self.assertEqual(len(report["rows"]),1)
        self.assertTrue(report["rows"][0]["current_verified"])
        self.assertEqual(v3_view(report,NOW)["status"],"ok")
        later=datetime(2026,12,27,21,tzinfo=timezone.utc)
        a=[dict(self.row["research_identity"],id="m",date="2026-12-27",status="finished",source_catalogue="PitchAPI /leagues",score_home=1,score_away=1)]
        report=build(state,self.work,self.reviews,a,later)
        self.assertTrue(report["rows"][0]["outcome"])
        self.assertFalse(report["rows"][0]["current_verified"])
        a[0]["away_team_id"]="wrong"
        self.assertIsNone(build(state,self.work,self.reviews,a,later)["rows"][0]["outcome"])

    def test_missing_review_and_stale_fail_closed(self):
        r=build(empty(),self.work,{"protocol":PROTOCOL,"reviews":{}},[],NOW)
        self.assertEqual(r["rows"],[])
        self.assertEqual(len(r["queue"]),1)
        self.work["scan_generated_at"]="2026-12-26T12:00:00+00:00"
        r=build(empty(),self.work,self.reviews,[],NOW)
        self.assertEqual(r["rows"],[])
        self.assertEqual(r["status"],"unavailable")

    def test_ordinary_profiles_never_top(self):
        d=dossier("BE",1,"Gent","2026/2027","2026-12-27",load())
        self.assertFalse(d["certified"])
        self.assertIsNotNone(d["ordinary_opponent_profile"])
        self.assertIsNone(dossier("BE",1,"Genk","2026/2027","2026-12-27",load())["ordinary_opponent_profile"])

    def test_explicit_negative_not_hidden_by_automatic_context(self):
        self.review["claims"][0]["decision"]=False
        report=build(empty(),self.work,self.reviews,[],NOW)
        self.assertIn("relative_strength",report["queue"][0]["missing"])
        self.assertEqual(report["rows"],[])

    def test_recent_history_hold_blocks_even_complete_review(self):
        self.row["history_refresh_required"]=True
        self.row["missing"]=["recent_history_refresh"]
        self.assertFalse(decide(self.row,self.review,NOW))
        report=build(empty(),self.work,self.reviews,[],NOW)
        self.assertEqual(report["rows"],[])
        self.assertTrue(report["queue"][0]["history_refresh_required"])
        self.assertIn("recent_history_refresh",report["queue"][0]["missing"])

    def test_team_goal_end_to_end_and_independent_result(self):
        row=copy.deepcopy(self.row)
        row.update(method="team_goal",side="home",flags=dict.fromkeys(FACTS["team_goal"],True))
        rev=copy.deepcopy(self.review)
        rev.update(method=row["method"],side=row["side"],flags=row["flags"])
        ev=rev["claims"][0]
        rev["claims"]=[dict(ev,team="H",criterion=c) for c in
                       ("relative_strength","appropriate_opponent","opponent_defensive_weakness")]
        rev["claims"].append(dict(self.review["claims"][1],team="H",direction="gain"))
        self.assertTrue(decide(row,rev,NOW))
        for index in range(len(rev["claims"])):
            invalid=copy.deepcopy(rev)
            del invalid["claims"][index]
            self.assertFalse(decide(row,invalid,NOW))
        work=dict(self.work,rows=[row,self.row])
        reviews={"protocol":PROTOCOL,"reviews":{key(row):rev,key(self.row):self.review}}
        state=empty()
        result=build(state,work,reviews,[],NOW)
        self.assertEqual(len(result["rows"]),2)
        final=[dict(row["research_identity"],id="m",date="2026-12-27",status="finished",
                    source_catalogue="PitchAPI /leagues",score_home=1,score_away=0)]
        result=build(state,work,reviews,final,datetime(2026,12,27,21,tzinfo=timezone.utc))
        outcomes={r["method"]:r["outcome"] for r in result["rows"]}
        self.assertEqual(outcomes,{"team_goal":True,"ldem":False})

    def test_triage_preserves_all_candidates_and_prioritises_certified(self):
        rows=[]
        for i,stage in enumerate(("unclassified_target","approved_target_pending",
                                  "certified_opponent_pending","certified_context_pending",
                                  "documented_block","history_hold","fixture_hold")):
            row=copy.deepcopy(self.row)
            row.update(match_id=str(i),structural_admission=False,
                       structural_status="structural_review_pending",
                       structural_dossiers={"away":{}})
            target=row["structural_dossiers"]["away"]
            if stage=="approved_target_pending":target["user_approved_level"]="TOP2"
            if stage=="certified_opponent_pending":target["certified"]=True
            if stage=="certified_context_pending":row["structural_admission"]=True
            if stage=="documented_block":target["ordinary_opponent_profile"]={"profile":"ordinary"}
            if stage=="history_hold":row["history_refresh_required"]=True
            if stage=="fixture_hold":row["fixture_hold"]={"reason":"postponed"}
            self.assertEqual(review_stage(row),stage)
            rows.append(row)
        result=build(empty(),dict(self.work,rows=rows),{"protocol":PROTOCOL,"reviews":{}},[],NOW)
        self.assertEqual(len(result["queue"]),7)
        self.assertEqual(result["queue"][0]["review_stage"],"certified_context_pending")
        self.assertEqual(result["rows"],[])
        self.assertEqual(sum(result["review_triage"]["stages"].values()),7)
        self.assertEqual(result["review_triage"]["cohorts"]["ldem_D1"]["total"],7)

    def test_triage_unavailable_does_not_report_zero_coverage(self):
        self.work["scan_generated_at"]="2026-12-26T12:00:00+00:00"
        result=build(empty(),self.work,self.reviews,[],NOW)
        self.assertIsNone(result["review_triage"])

    def test_future_full_evidence_is_waiting_not_admitted(self):
        day="2026-12-29"
        kick=day+"T18:00:00+00:00"
        self.row["kickoff_datetime_utc"]=kick
        self.review["kickoff_datetime_utc"]=kick
        self.review["fixture_evidence"]["kickoff_datetime_utc"]=kick
        for c in self.review["claims"]:c["day"]=day
        state=empty()
        result=build(state,self.work,self.reviews,[],NOW)
        self.assertFalse(decide(self.row,self.review,NOW))
        self.assertEqual(state["observations"],{})
        self.assertEqual(result["rows"],[])
        q=result["queue"][0]
        self.assertEqual(q["review_stage"],"awaiting_match_day")
        self.assertEqual(q["missing"],[])
        self.assertEqual(q["next_check_date"],day)
        self.assertEqual(result["review_triage"]["stages"]["awaiting_match_day"],1)
        self.assertEqual(v3_view(result,NOW)["queue"][0]["review_stage"],"awaiting_match_day")
        # No premature readiness if a matching explicit review is negative.
        self.review["claims"][0]["decision"]=False
        q=build(empty(),self.work,self.reviews,[],NOW)["queue"][0]
        self.assertNotEqual(q["review_stage"],"awaiting_match_day")
        self.assertIn("relative_strength",q["missing"])
        self.review["claims"][0]["decision"]=True
        # Duplicate identity never becomes ready or admitted.
        dup=build(empty(),dict(self.work,rows=[self.row,self.row]),self.reviews,[],NOW)
        self.assertTrue(all(q["review_stage"]!="awaiting_match_day" for q in dup["queue"]))
        # Revalidate on the actual match day; yesterday's reviewed_at is stale.
        match_day=datetime(2026,12,29,12,tzinfo=timezone.utc)
        self.assertFalse(decide(self.row,self.review,match_day))
        self.review["reviewed_at"]=match_day.isoformat()
        self.assertTrue(decide(self.row,self.review,match_day))


    def test_triage_stake_blockers_do_not_change_admission_or_delete_rows(self):
        rows=[]
        for i,reason in enumerate(("outside_approved_gap","crossing_not_proven",None)):
            r=copy.deepcopy(self.row)
            r.update(match_id=str(i),structural_admission=True,structural_status="structural_certified",
                     missing=["stake"])
            if reason:
                r["automatic_context"]={"official":{"fixture":True,"stake":None,
                    "stake_diagnostic":{"status":reason}}}
            else:
                r.pop("automatic_context",None)
            rows.append(r)
        result=build(empty(),dict(self.work,rows=rows),{"protocol":PROTOCOL,"reviews":{}},[],NOW)
        self.assertEqual(len(result["queue"]),3)
        self.assertEqual(result["rows"],[])
        self.assertEqual(result["queue"][-1]["match_id"],"0")
        expected={"outside_approved_gap":1,"crossing_not_proven":1,"official_context_unverified":1}
        self.assertEqual(result["review_triage"]["stake_research_status"],expected)
        self.assertEqual(result["review_triage"]["cohorts"]["ldem_D1"]["stake_research_status"],expected)
        self.assertTrue(all("stake" in r["missing"] for r in result["queue"]))
