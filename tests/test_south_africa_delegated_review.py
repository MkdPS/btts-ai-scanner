import copy
import unittest
from datetime import datetime, timezone
from experiments.academy import opponent_profiles, south_africa_delegated_review as review
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class TSGalaxyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def d(self, name="TS Galaxy", cutoff="2026-12-29", season="2026/2027", division=1):
        return dossier("ZA", division, name, season, cutoff, self.data)

    def test_exact_profile_and_binding(self):
        for name in ("TS Galaxy", "TS Galaxy FC"):
            d = self.d(name)
            p = d["ordinary_opponent_profile"]
            self.assertEqual(p["classification"], "HORS_TOP")
            self.assertEqual(p["five_final_ranks"], [13,10,6,5,12])
            self.assertEqual(p["caf_entry_coverage_years"], list(range(2021,2026)))
            self.assertFalse(p["weak_opponent_automatically"])
            self.assertFalse(d["certified"])
            self.assertIsNone(d["user_expert_validation"])
            self.assertTrue(opponent_profiles.bound(d, review.LEAGUE, review.TEAM, review.SEASON))
            self.assertFalse(opponent_profiles.bound(d, review.LEAGUE, "wrong", review.SEASON))
            self.assertFalse(opponent_profiles.bound(d, review.LEAGUE, review.TEAM, "2027/2028"))
        self.assertIsNone(self.d(cutoff="2026-12-28")["ordinary_opponent_profile"])
        self.assertIsNone(self.d(season="2027/2028")["ordinary_opponent_profile"])
        self.assertIsNone(self.d(division=2)["ordinary_opponent_profile"])

    def test_fail_closed(self):
        for fault in ("rank", "market", "caf", "older", "cup", "id", "decision", "identity", "membership"):
            d = copy.deepcopy(self.d())
            a = copy.deepcopy(self.data[8]["south_africa_delegated_review"])
            caf = copy.deepcopy(self.data[8]["south_africa_review"])
            if fault == "rank":
                d["secondary_final_observations"][0]["rank"] = 4
            elif fault == "market":
                d["season_market_comparisons"][0]["rank_min"] = 4
            elif fault == "caf":
                caf["approved"]["caf_entries"][0]["CC"][0] = review.CLUB
            elif fault == "older":
                a["older_history"][0]["rank"] = 1
            elif fault == "cup":
                a["cup_history"].pop()
            elif fault == "id":
                a["team_id"] = "wrong"
            elif fault == "decision":
                d["automatic_opponent_decision_hold"] = True
            elif fault == "identity":
                a["identity_history"]["predecessor_results_inherited"] = True
            elif fault == "membership":
                d["verified_d1_membership_years"].pop()
            self.assertIsNone(review.verify(d,a,caf,"2026-12-29"),fault)

    def test_report_and_unchanged_production(self):
        now = datetime(2026,12,29,20,tzinfo=timezone.utc)
        teams = {review.TEAM:{"team_name":"TS Galaxy"}}
        scope = {"rows":[dict(country="ZA",division=1,provider_id=review.LEAGUE,status="provider_candidate_with_matches")]}
        cache = {"generated_at":now.isoformat(),"leagues":{review.LEAGUE:{"league_id":review.LEAGUE,"season":review.SEASON,"teams":teams}}}
        report = build(scope,cache,now,self.data)
        self.assertEqual(report["documented_opponents"],1)
        self.assertEqual(report["resolved_profiles"],1)
        self.assertFalse(report["production_activation"])
