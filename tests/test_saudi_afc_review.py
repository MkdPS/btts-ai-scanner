import copy
import unittest
from datetime import datetime, timezone
from experiments.academy import individual_certification, saudi_afc_review
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class SaudiAFCReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def d(self, name, cutoff="2026-12-29", season="2026/2027", division=1):
        return dossier("SA", division, name, season, cutoff, self.data)

    def test_exact_profiles_and_no_activation(self):
        for name,(level,league,team) in saudi_afc_review.BINDINGS.items():
            d = self.d(name)
            self.assertEqual(d["certified_level"], level)
            self.assertIsNone(d["user_approved_level"])
            self.assertIsNone(d["user_expert_validation"])
            self.assertEqual(d["verified_d1_membership_years"], list(range(2021,2026)))
            self.assertEqual(d["european_qualification_coverage"], [])
            self.assertEqual(d["individual_certification"]["decision_authority"],
                             "delegated_review_not_explicit_user_approval")
            self.assertTrue(individual_certification.bound(d, league, team))
            self.assertFalse(individual_certification.bound(d, league, "wrong"))
            self.assertFalse(self.d(name, "2026-12-28")["certified"])
            self.assertFalse(self.d(name, season="2027/2028")["certified"])
            self.assertFalse(self.d(name, division=2)["certified"])
        for name in ("Al Ittihad", "Al Shabab", "Al-Taawoun", "Al Fateh FC", "Al-Fayha", "Al-Ettifaq"):
            self.assertFalse(self.d(name)["certified"], name)
        self.assertEqual(self.d("Al Nassr FC")["individual_certification"]["continental_participation_years"],
                         [2021,2023,2024,2025])

    def test_missing_or_contradictory_evidence_fails_closed(self):
        base = self.d("Al Hilal")
        for fault in ("rank", "market", "campaign", "duplicate", "membership", "decision", "other_division", "title"):
            d = copy.deepcopy(base)
            a = copy.deepcopy(self.data[6]["saudi_afc_review"])
            if fault == "rank":
                d["secondary_final_observations"][0]["rank"] = 6
            elif fault == "market":
                d["season_market_comparisons"][0]["rank_max"] = 5
            elif fault == "campaign":
                d["sporting_context_observations"].pop()
            elif fault == "duplicate":
                a["clubs"].append(copy.deepcopy(a["clubs"][0]))
            elif fault == "membership":
                d["verified_d1_membership_years"].pop()
            elif fault == "decision":
                d["automatic_opponent_decision_hold"] = True
            elif fault == "other_division":
                d["documented_other_division_years"] = [2022]
            elif fault == "title":
                a["clubs"][0]["title_evidence"]["source_url"] = "https://example.com/"
            self.assertIsNone(saudi_afc_review.verify(d, a, "2026-12-29"), fault)

    def test_archive_has_positive_afc_evidence_only(self):
        a = copy.deepcopy(self.data[6]["saudi_afc_review"])
        observations = saudi_afc_review.observations(a)
        self.assertEqual(len(observations), 15)
        self.assertTrue(all(v["competition"].startswith("AFC_") for v in observations))
        a["campaigns"].append(copy.deepcopy(a["campaigns"][0]))
        with self.assertRaises(ValueError):
            saudi_afc_review.observations(a)

    def test_report(self):
        now = datetime(2026,12,29,10,tzinfo=timezone.utc)
        teams = {tid:{"team_name":name} for name,(_,_,tid) in saudi_afc_review.BINDINGS.items()}
        scope = {"rows":[dict(country="SA",division=1,provider_id="l_0Lpz1f",status="provider_candidate_with_matches")]}
        cache = {"generated_at":now.isoformat(),"leagues":{"l_0Lpz1f":{"league_id":"l_0Lpz1f","season":"2026/2027","teams":teams}}}
        report = build(scope,cache,now,self.data)
        self.assertEqual(report["certified_clubs"],2)
        self.assertEqual(report["summary"]["coverage"]["delegated_top"],2)
        self.assertFalse(report["production_activation"])
