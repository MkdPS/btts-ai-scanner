import copy
import unittest
from datetime import datetime, timezone

from experiments.academy import uae_top_review as review, individual_certification
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class UAETopReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def dossier(self, name, cutoff=review.DATE, data=None):
        return dossier("AE",1,name,review.SEASON,cutoff,data or self.data)

    def test_exact_top_reviews(self):
        for club,tid in [("Al Ain","t_1atj5j"),("Shabab Al Ahli","t_2LeCEz")]:
            d=self.dossier(club)
            self.assertEqual(d["certified_level"],"TOP1")
            self.assertTrue(individual_certification.bound(d,review.LEAGUE,tid))
            self.assertFalse(individual_certification.bound(d,review.LEAGUE,"wrong"))
            self.assertIsNone(d["ordinary_opponent_profile"])
            c=d["individual_certification"]
            self.assertEqual(c["decision_authority"],"delegated_review_not_explicit_user_approval")
            self.assertIsNone(d["user_approved_level"])
            self.assertEqual(c["older_history"][3]["stage"],"abandoned")
            self.assertIsNone(c["older_history"][3]["rank"])
        ain=self.dossier("Al Ain")["individual_certification"]
        self.assertEqual(ain["continental_participation_years"],[2023,2024])
        self.assertEqual(ain["afc_qualifying_only_years"],[2021])
        shabab=self.dossier("Shabab Al Ahli")["individual_certification"]
        self.assertEqual(shabab["afc_first_tier_main_stage_years"],[2021,2022,2025])
        self.assertEqual(shabab["afc_second_tier_main_stage_years"],[2024])
        self.assertEqual(shabab["afc_qualifying_only_years"],[2023])
        self.assertEqual(shabab["older_history"][0]["stage"],"pre_merger")
        self.assertIsNone(shabab["older_history"][0]["rank"])

    def test_hold_and_no_backdating(self):
        for club in review.HOLD:
            d=self.dossier(club)
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])
        for club in review.CAMPAIGNS:
            self.assertFalse(self.dossier(club,"2026-12-28")["certified"])

    def test_archive_corruption_fails_closed(self):
        for mutation in ("source","entries","identity","pre_merger"):
            data=list(self.data)
            a=copy.deepcopy(data[6]["uae_top_review"])
            if mutation=="source":
                a["entries"]["edition_entries"][0]["sources"].pop()
            elif mutation=="entries":
                a["entries"]["edition_entries"][3]["entries"].pop()
            elif mutation=="identity":
                a["review"]["clubs"][0]["provider_team_id"]="wrong"
            else:
                a["review"]["clubs"][1]["older_history"][0]["rank"]=3
            data[6]={**data[6],"uae_top_review":a}
            self.assertFalse(self.dossier("Al Ain",data=data)["certified"])
            self.assertFalse(self.dossier("Shabab Al Ahli",data=data)["certified"])

    def test_current_provider_coverage(self):
        now=datetime(2026,12,29,12,tzinfo=timezone.utc)
        teams={spec[0]:{"team_name":name} for name,spec in review.SPECS.items()}
        scope={"rows":[dict(country="AE",division=1,provider_id=review.LEAGUE,status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{review.LEAGUE:dict(league_id=review.LEAGUE,season=review.SEASON,teams=teams)}}
        r=build(scope,cache,now,self.data)
        self.assertEqual((r["certified_clubs"],r["documented_opponents"],r["resolved_profiles"]),(2,0,2))
        self.assertFalse(r["production_activation"])
