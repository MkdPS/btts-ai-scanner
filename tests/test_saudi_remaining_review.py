import copy
import unittest
from datetime import datetime, timezone

from experiments.academy import saudi_remaining_review as review, opponent_profiles
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class SaudiRemainingReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()

    def dossier(self,club,cutoff=review.DATE,data=None):
        return dossier("SA",1,club,review.SEASON,cutoff,data or self.data)

    def test_exact_profiles_and_context(self):
        for club,tid in [("Al-Fayha","t_2TmqKN"),("Al-Taawoun","t_4YFW8w")]:
            d=self.dossier(club)
            self.assertFalse(d["certified"])
            p=d["ordinary_opponent_profile"]
            self.assertEqual(p["classification"],"HORS_TOP")
            self.assertTrue(opponent_profiles.bound(d,review.LEAGUE,tid,review.SEASON))
            self.assertFalse(opponent_profiles.bound(d,review.LEAGUE,"wrong",review.SEASON))
            self.assertFalse(opponent_profiles.bound(d,review.LEAGUE,tid,"2027/2028"))
            self.assertFalse(p["weak_opponent_automatically"])
            self.assertEqual(p["decision_authority"],"delegated_review_not_explicit_user_approval")
            self.assertIsNone(d["user_approved_level"])
        fayha=self.dossier("Al-Fayha")["ordinary_opponent_profile"]
        self.assertEqual(fayha["afc_first_tier_main_stage_years"],[2023])
        self.assertEqual([(v["season_start"],v["rank"]) for v in fayha["older_history"] if v["division"]==2],[(2016,1),(2020,2)])
        taawoun=self.dossier("Al-Taawoun")["ordinary_opponent_profile"]
        self.assertEqual(taawoun["afc_first_tier_main_stage_years"],[2022])
        self.assertEqual(taawoun["afc_second_tier_main_stage_years"],[2024])
        self.assertEqual(len([v for v in taawoun["five_final_ranks"] if v<=4]),1)

    def test_hold_and_no_backdating(self):
        for club in review.HOLD:
            d=self.dossier(club)
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])
        for club in ("Al-Fayha","Al-Taawoun"):
            self.assertIsNone(self.dossier(club,"2026-12-28")["ordinary_opponent_profile"])

    def test_evidence_mutations_fail_closed(self):
        for fault in ("entry","identity","older","source","campaign"):
            data=list(self.data)
            a=copy.deepcopy(data[8]["saudi_remaining_review"])
            if fault=="entry":
                a["entries"]["edition_entries"][3]["entries"].pop()
            elif fault=="identity":
                a["review"]["clubs"][0]["team_id"]="wrong"
            elif fault=="older":
                a["review"]["clubs"][0]["older_history"][0]["division"]=1
            elif fault=="source":
                a["entries"]["edition_entries"][0]["sources"].pop()
            else:
                a["review"]["clubs"][0]["imported_campaigns"].clear()
            data[8]={**data[8],"saudi_remaining_review":a}
            self.assertIsNone(self.dossier("Al-Fayha",data=data)["ordinary_opponent_profile"])
        a=self.data[8]["saudi_remaining_review"]
        for fault in ("market","rank","campaign","hold"):
            d=self.dossier("Al-Taawoun")
            if fault=="market":
                d["season_market_comparisons"][0]["rank_min"]=1
            elif fault=="rank":
                d["secondary_final_observations"][0]["rank"]=1
            elif fault=="campaign":
                d["sporting_context_observations"].pop()
            else:
                d["automatic_opponent_decision_hold"]=True
            self.assertIsNone(review.verify(d,a,review.DATE),fault)

    def test_provider_coverage(self):
        now=datetime(2026,12,29,12,tzinfo=timezone.utc)
        teams={spec[0]:{"team_name":name} for name,spec in review.SPECS.items()}
        scope={"rows":[dict(country="SA",division=1,provider_id=review.LEAGUE,status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{review.LEAGUE:dict(league_id=review.LEAGUE,season=review.SEASON,teams=teams)}}
        r=build(scope,cache,now,self.data)
        self.assertEqual((r["certified_clubs"],r["documented_opponents"],r["resolved_profiles"]),(0,2,2))
        self.assertFalse(r["production_activation"])
