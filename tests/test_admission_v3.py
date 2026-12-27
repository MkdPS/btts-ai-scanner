import copy
import unittest
from datetime import datetime,timezone
from experiments.academy.admission_v3 import PROTOCOL,FACTS,build,empty,decide,key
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
