import copy
import unittest
from datetime import datetime, timezone
from experiments.academy import opponent_profiles, uae_ordinary_review as review
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class UAEOrdinaryReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def d(self, name, cutoff="2026-12-29", season=review.SEASON, division=1):
        return dossier("AE", division, name, season, cutoff, self.data)

    def test_exact_profiles_and_no_weak_opponent_inference(self):
        for name,spec in review.SPECS.items():
            tid = spec[0]
            d=self.d(name)
            p=d["ordinary_opponent_profile"]
            self.assertEqual(p["classification"],"HORS_TOP",name)
            self.assertFalse(p["weak_opponent_automatically"])
            self.assertFalse(d["certified"])
            self.assertIsNone(d["user_expert_validation"])
            self.assertEqual(p["afc_entry_coverage_years"],review.YEARS)
            self.assertEqual(p["afc_qualifying_only_years"],[2022] if name=="Bani Yas" else [])
            self.assertTrue(opponent_profiles.bound(d,review.LEAGUE,tid,review.SEASON))
            self.assertFalse(opponent_profiles.bound(d,review.LEAGUE,"wrong",review.SEASON))
            self.assertFalse(opponent_profiles.bound(d,review.LEAGUE,tid,"2027/2028"))
            self.assertIsNone(self.d(name,cutoff="2026-12-28")["ordinary_opponent_profile"])
            self.assertIsNone(self.d(name,season="2027/2028")["ordinary_opponent_profile"])
            self.assertIsNone(self.d(name,division=2)["ordinary_opponent_profile"])
            self.assertIsNone(p["older_history"][3]["rank"])
            self.assertEqual(p["older_history"][3]["stage"],"abandoned")
        for name in ("Al Ain","Al Jazira","Al Wasl","Al Wahda","Sharjah","Shabab Al Ahli","Dubai United","Hatta","Al Dhafra"):
            self.assertIsNone(self.d(name)["ordinary_opponent_profile"],name)

    def test_fail_closed(self):
        for fault in ("rank","market","missing_edition","entry","source","older","abandoned","title","cup",
                      "id","decision","duplicate","membership","qualifier","older_afc"):
            d=copy.deepcopy(self.d("Bani Yas"))
            a=copy.deepcopy(self.data[8]["uae_ordinary_review"])
            r=next(v for v in a["clubs"] if v["club"]=="Bani Yas")
            if fault=="rank":
                d["secondary_final_observations"][0]["rank"]=4
            elif fault=="market":
                d["season_market_comparisons"][0]["rank_min"]=4
            elif fault=="missing_edition":
                a["edition_entries"].pop()
            elif fault=="entry":
                a["edition_entries"][0]["entries"][0]=["Bani Yas","AFC_CL"]
            elif fault=="source":
                a["edition_entries"][0]["sources"][0]="https://example.com/"
            elif fault=="older":
                r["older_history"][0]["rank"]=1
            elif fault=="abandoned":
                r["older_history"][3]["rank"]=9
            elif fault=="title":
                r["league_title_season_starts"]=[2020]
            elif fault=="cup":
                r["cup_history"].pop()
            elif fault=="id":
                r["team_id"]="wrong"
            elif fault=="decision":
                d["automatic_opponent_decision_hold"]=True
            elif fault=="duplicate":
                a["clubs"].append(copy.deepcopy(r))
            elif fault=="membership":
                d["verified_d1_membership_years"].pop()
            elif fault=="qualifier":
                r["continental_entries"]=[]
            elif fault=="older_afc":
                r["older_afc_campaigns"].pop()
            self.assertIsNone(review.verify(d,a,"2026-12-29"),fault)

    def test_report_and_pending_evidence(self):
        now=datetime(2026,12,29,20,tzinfo=timezone.utc)
        teams={spec[0]:{"team_name":name} for name,spec in review.SPECS.items()}
        scope={"rows":[dict(country="AE",division=1,provider_id=review.LEAGUE,status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{review.LEAGUE:{"league_id":review.LEAGUE,"season":review.SEASON,"teams":teams}}}
        report=build(scope,cache,now,self.data)
        self.assertEqual(report["documented_opponents"],5)
        self.assertEqual(report["resolved_profiles"],5)
        self.assertFalse(report["production_activation"])
        self.assertEqual(len([v for v in self.data[8]["uae_ordinary_review"]["clubs"] if v["classification"] is None]),6)
