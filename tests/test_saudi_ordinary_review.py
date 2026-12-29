import copy
import unittest
from datetime import datetime, timezone
from experiments.academy import opponent_profiles, saudi_ordinary_review
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class SaudiOrdinaryReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def d(self, name, cutoff="2026-12-29", season="2026/2027", division=1):
        return dossier("SA", division, name, season, cutoff, self.data)

    def test_exact_profiles_and_no_weak_opponent_inference(self):
        for name,(league,team) in saudi_ordinary_review.BINDINGS.items():
            d = self.d(name)
            p = d["ordinary_opponent_profile"]
            self.assertEqual(p["classification"], "HORS_TOP")
            self.assertEqual(p["afc_entry_coverage_years"], list(range(2021,2026)))
            self.assertFalse(p["weak_opponent_automatically"])
            self.assertFalse(d["certified"])
            self.assertIsNone(d["user_approved_level"])
            self.assertIsNone(d["user_expert_validation"])
            self.assertTrue(opponent_profiles.bound(d, league, team, "2026/2027"))
            self.assertFalse(opponent_profiles.bound(d, league, "wrong", "2026/2027"))
            self.assertFalse(opponent_profiles.bound(d, league, team, "2027/2028"))
            self.assertIsNone(self.d(name, "2026-12-28")["ordinary_opponent_profile"])
            self.assertIsNone(self.d(name, season="2027/2028")["ordinary_opponent_profile"])
            self.assertIsNone(self.d(name, division=2)["ordinary_opponent_profile"])
        for name in ("Al Ittihad", "Al Shabab", "Al-Taawoun", "Al-Fayha", "Al Hilal", "Al Nassr FC"):
            # This earlier no-AFC-entry review must never itself classify these clubs.
            self.assertIsNone(saudi_ordinary_review.verify(self.d(name), self.data[8]["saudi_ordinary_review"], "2026-12-29"), name)
        for name in ("Al Ittihad", "Al Shabab", "Al Hilal", "Al Nassr FC"):
            self.assertIsNone(self.d(name)["ordinary_opponent_profile"], name)
        self.assertEqual(self.d("Al Fateh FC")["ordinary_opponent_profile"]["league_title_season_starts"], [2012])

    def test_fail_closed(self):
        base = self.d("Al-Ettifaq")
        for fault in ("rank", "market", "entries", "duplicate_entry", "entry_source", "older", "title", "binding",
                      "decision", "campaign", "duplicate_club", "membership"):
            d = copy.deepcopy(base)
            a = copy.deepcopy(self.data[8]["saudi_ordinary_review"])
            r = next(v for v in a["clubs"] if v["club"] == "Al-Ettifaq")
            if fault == "rank":
                d["secondary_final_observations"][0]["rank"] = 4
            elif fault == "market":
                d["season_market_comparisons"][0]["rank_min"] = 4
            elif fault == "entries":
                a["edition_entries"].pop()
            elif fault == "duplicate_entry":
                a["edition_entries"][0]["entries"][1] = a["edition_entries"][0]["entries"][0]
            elif fault == "entry_source":
                a["edition_entries"][1]["sources"][0] = "https://example.com/"
            elif fault == "older":
                r["older_final_ranks"][0]["rank"] = 1
            elif fault == "title":
                r["league_title_season_starts"] = []
            elif fault == "binding":
                r["team_id"] = "wrong"
            elif fault == "decision":
                d["automatic_opponent_decision_hold"] = True
            elif fault == "campaign":
                d["sporting_context_observations"] = [{"competition":"AFC_CL"}]
            elif fault == "duplicate_club":
                a["clubs"].append(copy.deepcopy(r))
            elif fault == "membership":
                d["verified_d1_membership_years"].pop()
            self.assertIsNone(saudi_ordinary_review.verify(d, a, "2026-12-29"), fault)

    def test_report_and_pending_evidence(self):
        now = datetime(2026,12,29,14,tzinfo=timezone.utc)
        teams = {tid:{"team_name":name} for name,(_,tid) in saudi_ordinary_review.BINDINGS.items()}
        scope = {"rows":[dict(country="SA",division=1,provider_id="l_0Lpz1f",status="provider_candidate_with_matches")]}
        cache = {"generated_at":now.isoformat(),"leagues":{"l_0Lpz1f":{"league_id":"l_0Lpz1f","season":"2026/2027","teams":teams}}}
        report = build(scope,cache,now,self.data)
        self.assertEqual(report["documented_opponents"],2)
        self.assertEqual(report["resolved_profiles"],2)
        self.assertFalse(report["production_activation"])
        a = self.data[8]["saudi_ordinary_review"]
        self.assertEqual(len([v for v in a["clubs"] if v["classification"] is None]),4)
