import copy
import unittest
from datetime import datetime, timezone
from experiments.academy import d2_relegation_disparity as mixed
from experiments.academy.structural_dossiers_v3 import dossier, load, enrich, expert_match_levels
from experiments.academy.context_v3 import disparity
from experiments.academy.admission_v3 import decide


class RelegationDisparityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds=load()
        cls.now=datetime(2027,1,1,12,tzinfo=timezone.utc)
        cls.league="l_4DWyTT"
        cls.season="2026/2027"
        cls.snapshots=mixed.load()
        cls.cache={"leagues":{cls.league:{"league_id":cls.league,"season":cls.season,
                   "teams":{r["team_id"]:{"team_name":r["team_name"]} for r in cls.snapshots[0]["rows"]}}}}
        cls.scope={"rows":[dict(provider_id=cls.league,country="EN",division=2,status="provider_candidate_with_matches")]}

    def row(self):
        return dict(method="ldem",division=2,side="away",match_id="synthetic_relegation_test",
                    kickoff_datetime_utc="2027-01-02T12:30:00+00:00",home_team="Millwall",away_team="Wolverhampton Wanderers",
                    research_identity=dict(league_id=self.league,season=self.season,home_team_id="t_4KTkpO",away_team_id="t_18kSmS"),
                    missing=["approved_structural_levels","relative_strength","stake"])

    def test_actual_documentary_path_and_market_snapshot_do_not_certify_match(self):
        row=self.row()
        enrich(dict(status="fresh",rows=[row]),self.cache,self.scope,self.now,self.ds,
               {"schema":"academy-structural-evidence-v1","records":[]})
        ev=mixed.evidence(row)
        self.assertIsNotNone(ev)
        self.assertEqual(sum(c["superior_division"] for c in ev["comparisons"]),5)
        self.assertEqual((ev["target_eur_m"],ev["opponent_eur_m"]),(231.38,85.83))
        self.assertFalse(row["structural_admission"])
        self.assertFalse(row["d2_relegation_review"]["match_admission"])
        self.assertIsNone(expert_match_levels(row))
        self.assertIsNone(disparity(row)["decision"])
        # A synthetic, independently accepted opponent profile demonstrates
        # the wiring; it is deliberately not inserted into the real registry.
        row["structural_dossiers"]["home"]["ordinary_opponent_profile"]=dict(
            league_id=self.league,team_id="t_4KTkpO",season=self.season,classification="HORS_TOP")
        row.update(structural_admission=True,structural_admission_basis="expert_with_five_season_evidence")
        self.assertEqual(disparity(row)["comparison_basis"],mixed.POLICY)
        self.assertTrue(disparity(row)["decision"])
        self.assertTrue(disparity(dict(row,method="team_goal"))["decision"])
        self.assertFalse(decide(row,{},self.now))
        for case in ("two_equal_divisions","not_recently_relegated","no_approval","altered_values","wrong_binding","expired","ldem_home"):
            bad=copy.deepcopy(row);a=bad["structural_dossiers"]["away"];b=bad["structural_dossiers"]["home"]
            if case=="two_equal_divisions":
                for p in b["historical_division_path"][:2]:p["division"]=1
            if case=="not_recently_relegated":a["historical_division_path"][-1]["division"]=2
            if case=="no_approval":a["user_expert_validation"]=None
            if case=="altered_values":bad["d2_current_market"]["clubs"]["t_18kSmS"]["eur_m"]=999
            if case=="wrong_binding":a["team_id"]="other"
            if case=="expired":bad["kickoff_datetime_utc"]="2027-02-01T12:30:00+00:00"
            if case=="ldem_home":bad["side"]="home"
            self.assertIsNone(disparity(bad)["decision"],case)

    def test_lower_tier_membership_supports_disparity_but_not_admission(self):
        for club,tid,tiers in (
            ("Bolton Wanderers","t_3x7xvo",[3,3,3,3,3]),
            ("Wrexham","t_1YgWVR",[5,5,4,3,2]),
        ):
            with self.subTest(club=club):
                row=self.row()
                row["home_team"]=club
                row["research_identity"]["home_team_id"]=tid
                enrich(dict(status="fresh",rows=[row]),self.cache,self.scope,self.now,self.ds,
                       {"schema":"academy-structural-evidence-v1","records":[]})
                review=row["structural_dossiers"]["home"]["d2_division_history_review"]
                self.assertEqual(review["missing_division_years"],[])
                self.assertFalse(review["admission_use"])
                ev=mixed.evidence(row)
                self.assertIsNotNone(ev)
                self.assertEqual([x["opponent_division"] for x in ev["comparisons"]],tiers)
                self.assertFalse(row["d2_relegation_review"]["match_admission"])
                self.assertFalse(row["structural_admission"])
                self.assertFalse(decide(row,{},self.now))

    def test_spanish_snapshot_supports_mixed_proof_only_after_target_approval(self):
        league="l_3kyHLd"
        spanish=next(s for s in self.snapshots if s["league_id"]==league)
        cache={"leagues":{league:{"league_id":league,"season":self.season,
                "teams":{r["team_id"]:{"team_name":r["team_name"]} for r in spanish["rows"]}}}}
        scope={"rows":[dict(provider_id=league,country="ES",division=2,status="provider_candidate_with_matches")]}
        row=dict(method="team_goal",division=2,side="home",match_id="synthetic_es2_test",
                 home_team="Girona",away_team="Sabadell",kickoff_datetime_utc="2027-01-02T15:15:00Z",
                 research_identity=dict(league_id=league,season=self.season,
                                      home_team_id="t_1pKstK",away_team_id="t_0zUYIo"),
                 missing=["approved_structural_levels","relative_strength","stake"])
        enrich(dict(status="fresh",rows=[row]),cache,scope,self.now,self.ds,
               {"schema":"academy-structural-evidence-v1","records":[]})
        self.assertIn("d2_current_market",row)
        self.assertFalse(row["structural_admission"])
        target=row["structural_dossiers"]["home"]
        target.update(user_expert_validation=None,user_approved_level=None)
        self.assertIsNone(mixed.evidence(row))
        # A hypothetical, identity-bound approval is confined to this test.
        target.update(user_approved_level="TOP1",
                      user_expert_validation=dict(expert_classification="TOP1",decision_date="2027-01-01",
                           league_id=league,team_id="t_1pKstK",season=self.season))
        proof=mixed.evidence(row)
        self.assertIsNotNone(proof)
        self.assertEqual(sum(c["superior_division"] for c in proof["comparisons"]),4)
        self.assertEqual((proof["target_eur_m"],proof["opponent_eur_m"]),(63.65,12.60))
        self.assertFalse(decide(row,{},self.now))

    def test_market_requires_complete_current_same_league_roster(self):
        row=self.row()
        self.assertIsNotNone(mixed.market_pair(row,self.cache,self.now,self.snapshots))
        bad=copy.deepcopy(self.cache);bad["leagues"][self.league]["teams"].pop("t_4KTkpO")
        self.assertIsNone(mixed.market_pair(row,bad,self.now,self.snapshots))
        bad=copy.deepcopy(self.snapshots);bad[0]["rows"][0]["team_name"]="wrong"
        self.assertIsNone(mixed.market_pair(row,self.cache,self.now,bad))
        self.assertIsNone(mixed.market_pair(dict(row,kickoff_datetime_utc="2027-02-01T12:30:00+00:00"),
                                           self.cache,self.now,self.snapshots))


if __name__ == "__main__":
    unittest.main()
