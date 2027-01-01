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

    def test_spanish_snapshot_uses_both_approved_clubs_and_lower_tier_path(self):
        league="l_3kyHLd"
        spanish=next(s for s in self.snapshots if s["league_id"]==league)
        cache={"leagues":{league:{"league_id":league,"season":self.season,
                "teams":{r["team_id"]:{"team_name":r["team_name"]} for r in spanish["rows"]}}}}
        scope={"rows":[dict(provider_id=league,country="ES",division=2,status="provider_candidate_with_matches")]}
        row=dict(method="team_goal",division=2,side="home",match_id="m_2IwNWz",
                 home_team="Girona",away_team="Sabadell",kickoff_datetime_utc="2027-01-02T15:15:00Z",
                 research_identity=dict(league_id=league,season=self.season,
                                      home_team_id="t_1pKstK",away_team_id="t_0zUYIo"),
                 missing=["approved_structural_levels","relative_strength","stake"])
        enrich(dict(status="fresh",rows=[row]),cache,scope,self.now,self.ds,
               {"schema":"academy-structural-evidence-v1","records":[]})
        self.assertIn("d2_current_market",row)
        self.assertTrue(row["structural_admission"])
        self.assertNotIn("approved_structural_levels",row["missing"])
        self.assertTrue(disparity(row)["decision"])
        self.assertEqual(expert_match_levels(row)["opponent_level"],"HORS_TOP")
        self.assertFalse(row["structural_dossiers"]["away"]["certified"])
        self.assertFalse(row["d2_relegation_review"]["match_admission"])
        self.assertIn("stake",row["missing"])
        # Context may reuse this opponent category, but rank and defensive
        # evidence are still independently required.
        from experiments.academy.qualitative_context_v3 import evaluate
        row["context_roster_ids"]=list(cache["leagues"][league]["teams"])
        result=evaluate(row,self.now,True)
        self.assertTrue(result["appropriate_opponent"]["ordinary_profile"])
        self.assertIsNone(result["appropriate_opponent"]["decision"])
        self.assertIsNone(result["opponent_defensive_weakness"]["decision"])
        self.assertFalse(decide(row,{},self.now))
        for case in ("no_opponent_approval","wrong_opponent_identity","future_decision",
                     "no_decision_reference","opponent_top","no_target_approval","wrong_market"):
            bad=copy.deepcopy(row)
            a=bad["structural_dossiers"]["home"];b=bad["structural_dossiers"]["away"]
            if case=="no_opponent_approval":b["user_expert_validation"]=None
            if case=="wrong_opponent_identity":b["user_expert_validation"]["team_id"]="other"
            if case=="future_decision":b["user_expert_validation"]["decision_date"]="2027-01-02"
            if case=="no_decision_reference":b["user_expert_validation"]["decision_reference"]=""
            if case=="opponent_top":b["user_expert_validation"]["expert_classification"]="TOP3"
            if case=="no_target_approval":a["user_expert_validation"]=None
            if case=="wrong_market":bad["d2_current_market"]["clubs"]["t_0zUYIo"]["eur_m"]=1
            self.assertIsNone(disparity(bad)["decision"],case)
            self.assertIsNone(evaluate(bad,self.now,None)["appropriate_opponent"]["decision"],case)
        proof=mixed.evidence(row)
        self.assertIsNotNone(proof)
        self.assertEqual(sum(c["superior_division"] for c in proof["comparisons"]),4)
        self.assertEqual((proof["target_eur_m"],proof["opponent_eur_m"]),(63.65,12.60))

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
