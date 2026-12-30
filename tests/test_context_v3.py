import copy
import unittest
from datetime import datetime,timezone
from experiments.academy.context_v3 import disparity,official_context,verified_fixture
NOW=datetime(2026,12,27,6,tzinfo=timezone.utc)
YEARS=list(range(2021,2026))
def dossier(rank,value,level=None,ordinary=False):
    return dict(expected_seasons=YEARS,certified=bool(level),certified_level=level,ordinary_opponent_profile={"scope":"documented_opponent_only"} if ordinary else None,
                official_final_recurrence={"top_four":5 if rank<=4 else 0},official_final_observations=[dict(season=y,rank=rank) for y in YEARS],
                season_market_comparisons=[dict(season_start=y,effective_date=None,historical_roster_matches_archive=True,eur_m=value,rank_min=rank,rank_max=rank) for y in YEARS])
class ContextTests(unittest.TestCase):
    def setUp(self):
        league="l_4WFCIZ";ident=dict(league_id=league,season="2026/2027",home_team_id="A",away_team_id="B")
        self.r=dict(match_id="m",method="team_goal",side="home",division=1,kickoff_datetime_utc="2026-12-27T16:30:00Z",research_identity=ident,
                    structural_admission=True,structural_dossiers={"home":dossier(2,100,"TOP2"),"away":dossier(8,40,ordinary=True)},context_roster_ids=list("ABCDEF"))
        url="https://www.premierleague.com/en/tables"
        self.s=dict(league_id=league,season=ident["season"],division=1,as_of="2026-12-27T05:30:00Z",verified=True,
                    table_source=url,calendar_source=url,rules_source=url,round_id="16",
                    standings=[dict(team_id=t,rank=i,points=p,played=15) for i,(t,p) in enumerate(zip("CABDEF",[40,32,30,20,15,12]),1)],
                    fixtures=[dict(match_id=m,home_team_id=h,away_team_id=a,kickoff_datetime_utc=self.r["kickoff_datetime_utc"],round_id="16",status="not_started") for m,h,a in [("m","A","B"),("n","C","D"),("o","E","F")]],
                    boundaries=[dict(rank=2,kind="champions_league")])
    def test_disparity_joint_not_value_only(self):
        self.assertTrue(disparity(self.r)["decision"])
        self.r["structural_dossiers"]["away"]["official_final_observations"][0]["rank"]=1
        self.assertTrue(disparity(self.r)["decision"])
        self.r["structural_dossiers"]["away"]["official_final_observations"][1]["rank"]=1
        self.assertIsNone(disparity(self.r)["decision"])
        self.r["structural_admission"]=False
        self.assertIsNone(disparity(self.r)["decision"])
    def test_official_stake_defend_and_gain(self):
        v=official_context(self.r,self.s,NOW);self.assertTrue(v["fixture"]);self.assertTrue(v["stake"]);self.assertEqual(v["evidence"]["direction"],"defend")
        self.r["side"]="away";v=official_context(self.r,self.s,NOW);self.assertTrue(v["stake"]);self.assertEqual(v["evidence"]["direction"],"gain")
        self.r["method"]="ldem";self.assertIsNone(official_context(self.r,self.s,NOW)["stake"])
    def test_ambiguous_stale_or_unofficial_context(self):
        for edit in ("gap","source","round","identity","stale"):
            s=copy.deepcopy(self.s)
            if edit=="gap":s["standings"][2]["points"]=29
            if edit=="source":s["table_source"]="https://example.org"
            if edit=="round":s["fixtures"].pop()
            if edit=="identity":s["fixtures"][0]["match_id"]="bad"
            if edit=="stale":s["as_of"]="2026-12-25T05:00:00Z"
            self.assertIsNone(official_context(self.r,s,NOW)["stake"],edit)
    def test_fixture_explicit_independent(self):
        check=dict(match_id="m",research_identity=self.r["research_identity"],kickoff_datetime_utc=self.r["kickoff_datetime_utc"],division=1,competition_type="league",source_url="https://www.premierleague.com/en/news/1",confirmed=True,reviewed_at="2026-12-27T05:00:00Z")
        self.assertTrue(verified_fixture(self.r,check,NOW))
        check["competition_type"]="cup";self.assertFalse(verified_fixture(self.r,check,NOW))
    def test_partial_review_completed_by_approved_auto_context(self):
        from experiments.academy.admission_v3 import decide,PROTOCOL,FACTS
        r=self.r;r["flags"]=dict.fromkeys(FACTS["team_goal"],True);r["official_context_snapshot"]=self.s
        review={k:r[k] for k in ("match_id","method","side","division","research_identity","kickoff_datetime_utc","flags")}
        review.update(protocol=PROTOCOL,reviewed_at=NOW.isoformat(),claims=[])
        evidence=dict(source_url="https://example.org/review",published_date="2026-12-26",reviewer="reviewer",reason="documented context",league="l_4WFCIZ",day="2026-12-27",home="A",away="B",team="A",outcome_blinded=True,decision=True)
        for criterion in ("appropriate_opponent","opponent_defensive_weakness"):review["claims"].append(evidence|{"criterion":criterion})
        self.assertTrue(decide(r,review,NOW))
        review["claims"].append(evidence|{"criterion":"relative_strength","decision":False})
        self.assertFalse(decide(r,review,NOW))

    def test_verified_criteria_not_listed_as_missing(self):
        from experiments.academy.context_v3 import enrich
        self.r["missing"]=["league_fixture_verification","relative_strength","stake","appropriate_opponent"]
        league=self.r["research_identity"]["league_id"]
        cache={"leagues":{league:{"teams":dict.fromkeys("ABCDEF",{})}}}
        report={"status":"fresh","rows":[self.r]}
        enrich(report,cache,{"snapshots":[self.s],"fixture_checks":[]},NOW)
        self.assertEqual(self.r["missing"],["appropriate_opponent"])
        self.assertEqual(report["context_coverage"],{"disparity_verified":1,"fixture_verified":1,"stake_verified":1})

    def test_expired_positive_snapshot_does_not_block_current_evidence(self):
        from experiments.academy.context_v3 import enrich,active_registry
        stale=copy.deepcopy(self.s);stale["as_of"]="2026-12-25T05:30:00Z"
        league=self.r["research_identity"]["league_id"]
        cache={"leagues":{league:{"teams":dict.fromkeys("ABCDEF",{})}}}
        report={"status":"fresh","rows":[self.r]}
        registry={"snapshots":[stale,self.s],"fixture_checks":[]}
        enrich(report,cache,registry,NOW)
        self.assertTrue(self.r["automatic_context"]["official"]["stake"])
        self.assertEqual(len(registry["snapshots"]),2)
        # Unknown, negative or contradictory current proof remains blocking.
        for conflicting in (dict(stale,verified=False),dict(stale,as_of=None),
                            dict(self.s,verified=False),dict(self.s,as_of="2026-12-28T05:30:00Z"),self.s):
            registry["snapshots"]=[conflicting,self.s]
            enrich(report,cache,registry,NOW)
            self.assertIsNone(self.r["automatic_context"]["official"]["stake"])
        checks=[dict(confirmed=True,reviewed_at="2026-12-19T05:00:00Z"),
                dict(confirmed=False,reviewed_at="2026-12-19T05:00:00Z"),
                dict(confirmed=True,reviewed_at="2026-12-20T06:00:00Z")]
        self.assertEqual(active_registry({"fixture_checks":checks},NOW)["fixture_checks"],checks)

    def targeted_case(self):
        from datetime import timedelta
        now=NOW+timedelta(days=1)
        r=copy.deepcopy(self.r);s=copy.deepcopy(self.s)
        r["kickoff_datetime_utc"]="2026-12-28T16:30:00Z"
        s.update(as_of="2026-12-28T05:30:00Z",calendar_mode="targeted",completed_match_reconciled=True)
        s["fixtures"]=s["fixtures"][:1]
        s["fixtures"][0]["kickoff_datetime_utc"]=r["kickoff_datetime_utc"]
        return r,s,now

    def test_targeted_gap_zero_to_four_without_guessing_ties(self):
        r,s,now=self.targeted_case()
        for gap in (0,1,2,3,4):
            s["standings"][2]["points"]=32-gap
            result=official_context(r,s,now)
            self.assertTrue(result["fixture"])
            if gap<=2:
                self.assertTrue(result["stake"],gap)
                self.assertEqual(result["evidence"]["urgency"],"maximum" if gap<=1 else "strong")
                self.assertEqual(result["evidence"]["calendar_mode"],"targeted")
            else:
                self.assertIsNone(result["stake"],gap)
        # Same approved threshold for conquest, but LDEM cannot gain a place.
        s["standings"][2]["points"]=31
        r["side"]="away"
        self.assertEqual(official_context(r,s,now)["evidence"]["direction"],"gain")
        r["method"]="ldem"
        self.assertIsNone(official_context(r,s,now)["stake"])

    def test_targeted_missing_direct_competitor_and_contradictions(self):
        r,s,now=self.targeted_case()
        self.assertTrue(official_context(r,s,now)["stake"])
        s["standings"][3]["points"]=29  # can overtake the target at 32 with 3, or tie
        self.assertIsNone(official_context(r,s,now)["stake"])
        # Once the relevant competitor is verified, no E/F fixture needed.
        f=copy.deepcopy(self.s["fixtures"][1]);f["kickoff_datetime_utc"]=r["kickoff_datetime_utc"]
        s["fixtures"].append(f)
        self.assertTrue(official_context(r,s,now)["stake"])
        for altered in (dict(s,completed_match_reconciled=False),dict(s,as_of="2026-12-26T05:30:00Z"),
                        dict(s,season="2027/2028"),dict(s,fixtures=s["fixtures"]+[s["fixtures"][0]]),
                        dict(s,calendar_source="https://example.org")):
            self.assertIsNone(official_context(r,altered,now)["stake"])
        # Old observation dates cannot activate the newly approved mode.
        self.assertIsNone(official_context(self.r,dict(self.s,calendar_mode="targeted",completed_match_reconciled=True),NOW)["stake"])

    def test_targeted_snapshot_cannot_override_negative_fixture_review(self):
        from experiments.academy.context_v3 import enrich
        r,s,now=self.targeted_case()
        league=r["research_identity"]["league_id"]
        cache={"leagues":{league:{"teams":dict.fromkeys("ABCDEF",{})}}}
        r["missing"]=["league_fixture_verification","stake"]
        report={"status":"fresh","rows":[r]}
        enrich(report,cache,{"snapshots":[s],"fixture_checks":[{"match_id":"m","confirmed":False}]},now)
        self.assertIsNone(r["official_context_snapshot"])
        self.assertIsNone(r["automatic_context"]["official"]["stake"])
        self.assertIn("stake",r["missing"])


    def test_structural_opponent_priorities_deduplicate_and_fail_closed(self):
        from experiments.academy.context_v3 import structural_opponent_priorities
        r=copy.deepcopy(self.r)
        r.update(home_team="Certified TOP",away_team="Unknown opponent",
                 structural_status="structural_review_pending",structural_admission=False)
        ident=r["research_identity"]
        for side,d in r["structural_dossiers"].items():
            d.update(team_id=ident[side+"_team_id"],league_id=ident["league_id"],season=ident["season"])
        o=r["structural_dossiers"]["away"]
        o.update(certified=False,ordinary_opponent_profile=None,pending=["five_seasons_relative_transfermarkt"],
                 expected_seasons=YEARS,comparable_season_market_years=YEARS[1:],
                 historical_division_path=[{"season_start":YEARS[0],"division":2}])
        # Two rows of one fixture must not become two distinct priorities.
        rows=[r,copy.deepcopy(r)]
        second=copy.deepcopy(r)
        second.update(match_id="m2",kickoff_datetime_utc="2026-12-28T16:30:00Z")
        rows.append(second)
        report={"status":"fresh","rows":rows}
        p=structural_opponent_priorities(report,NOW)
        self.assertEqual(len(p),1)
        self.assertEqual(p[0]["fixtures"],2)
        self.assertEqual(p[0]["first_kickoff"],r["kickoff_datetime_utc"].replace("Z","+00:00"))
        self.assertEqual(p[0]["missing_market_years"],[YEARS[0]])
        self.assertEqual(p[0]["documented_other_division_years"],[YEARS[0]])
        self.assertFalse(p[0]["admission_use"])
        self.assertFalse(structural_opponent_priorities(dict(report,status="unavailable"),NOW))
        from unittest.mock import patch
        with patch("experiments.academy.context_v3.research_deferred_outside_gap", side_effect=lambda candidate,now: candidate["match_id"]=="m"):
            remaining=structural_opponent_priorities(report,NOW)
            self.assertEqual(remaining[0]["fixtures"],1)
            self.assertEqual(remaining[0]["matches"][0]["match_id"],"m2")
        for change in ({"fixture_hold":"hold"},{"negative_top_evidence":True},
                       {"history_refresh_required":True},{"structural_status":"user_approved_level_ineligible"},
                       {"kickoff_datetime_utc":"2026-12-26T16:30:00Z"}):
            self.assertFalse(structural_opponent_priorities({"status":"fresh","rows":[dict(r,**change)]},NOW))
        conflict=copy.deepcopy(r);conflict["structural_dossiers"]["away"]["pending"]=["other"]
        self.assertFalse(structural_opponent_priorities({"status":"fresh","rows":[r,conflict]},NOW))


    def test_stake_diagnostic_distinguishes_gap_and_missing_evidence(self):
        r,s,now=self.targeted_case()
        v=official_context(r,s,now)
        self.assertTrue(v["stake"])
        self.assertEqual(v["stake_diagnostic"]["status"],"verified")
        s["standings"][2]["points"]=28
        v=official_context(r,s,now)
        self.assertIsNone(v["stake"])
        self.assertEqual(v["stake_diagnostic"]["status"],"outside_approved_gap")
        self.assertEqual(v["stake_diagnostic"]["boundaries"][0]["gap_points"],4)
        s["standings"][2]["points"]=29
        v=official_context(r,s,now)
        self.assertIsNone(v["stake"])
        self.assertEqual(v["stake_diagnostic"]["status"],"crossing_not_proven")
        s["standings"][3]["points"]=29
        v=official_context(r,s,now)
        self.assertIsNone(v["stake"])
        self.assertEqual(v["stake_diagnostic"],{"status":"missing_direct_competitor_fixtures","team_ids":["D"]})
        invalid=dict(s,verified=False)
        v=official_context(r,invalid,now)
        self.assertIsNone(v["fixture"])
        self.assertNotIn("stake_diagnostic",v)
        r,s,now=self.targeted_case()
        r.update(side="away",method="ldem")
        v=official_context(r,s,now)
        self.assertIsNone(v["stake"])
        self.assertEqual(v["stake_diagnostic"]["status"],"no_eligible_strategic_boundary")

    def test_research_deferral_is_fresh_and_advisory(self):
        from experiments.academy.context_v3 import research_deferred_outside_gap, enrich
        r,s,now=self.targeted_case()
        s["standings"][2]["points"]=28
        r["official_context_snapshot"]=s
        self.assertTrue(research_deferred_outside_gap(r,now))
        self.assertFalse(research_deferred_outside_gap(dict(r,official_context_snapshot=None),now))
        self.assertFalse(research_deferred_outside_gap(dict(r,official_context_snapshot=dict(s,as_of="2026-12-26T05:30:00Z")),now))
        # Never defer unknown gaps or a genuine eligible boundary.
        s["standings"][2]["points"]=29
        self.assertFalse(research_deferred_outside_gap(r,now))
        s["standings"][2]["points"]=28
        r.update(home_team="A",away_team="B",structural_status="structural_review_pending",
                 structural_admission=False,missing=["stake","approved_structural_levels"])
        r["structural_dossiers"]["home"].update(certified=False,certified_level=None)
        league=r["research_identity"]["league_id"]
        cache={"leagues":{league:{"teams":dict.fromkeys("ABCDEF",{})}}}
        report={"status":"fresh","rows":[r]}
        enrich(report,cache,{"snapshots":[s],"fixture_checks":[]},now)
        self.assertEqual(report["structural_target_priorities"],[])
        self.assertEqual(report["context_coverage"]["research_rows_deferred_outside_gap"],1)
        self.assertIn("stake",r["missing"])
        s["standings"][2]["points"]=29
        enrich(report,cache,{"snapshots":[s],"fixture_checks":[]},now)
        self.assertEqual(len(report["structural_target_priorities"]),1)
        self.assertNotIn("research_rows_deferred_outside_gap",report["context_coverage"])
