import copy
import unittest

from experiments.academy import china_continental_review as review
from experiments.academy.structural_dossiers_v3 import dossier, load


class ChinaContinentalReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datasets = load()

    def dossier(self, club, cutoff=review.DATE, datasets=None):
        return dossier("CN", 1, club, review.SEASON, cutoff, datasets or self.datasets)

    def test_exact_resolutions(self):
        top = self.dossier("Shanghai Port")
        self.assertEqual(top["certified_level"], "TOP1")
        cert = top["individual_certification"]
        self.assertEqual(cert["provider_team_id"], "t_2rZHg4")
        self.assertEqual(cert["afc_main_stage_years"], [2024,2025])
        self.assertEqual(cert["afc_qualifying_only_years"], [2021,2023])
        self.assertEqual(cert["afc_withdrawn_before_play_years"], [2022])
        self.assertIsNone(top["ordinary_opponent_profile"])
        for club,tid in [("Henan","t_2G34Jh"),("Tianjin Jinmen Tiger","t_3yOkMc")]:
            d = self.dossier(club)
            self.assertFalse(d["certified"])
            p = d["ordinary_opponent_profile"]
            self.assertEqual((p["classification"],p["league_id"],p["team_id"]),("HORS_TOP",review.LEAGUE,tid))
            self.assertFalse(p["weak_opponent_automatically"])
            self.assertEqual(p["afc_main_stage_years"], [])
            self.assertEqual(p["decision_authority"], "delegated_review_not_explicit_user_approval")

    def test_pending_and_no_backdating(self):
        for club in ["Shandong Taishan","Shanghai Shenhua","Beijing Guoan","Wuhan Three Towns"]:
            d = self.dossier(club)
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])
        for club in ["Shanghai Port","Henan","Tianjin Jinmen Tiger"]:
            d = self.dossier(club,"2026-12-28")
            self.assertFalse(d["certified"])
            self.assertIsNone(d["ordinary_opponent_profile"])

    def test_modified_archive_fails_closed(self):
        for field in ("entry","identity","source","classification"):
            data = list(self.datasets)
            a = copy.deepcopy(data[6]["china_continental_review"])
            if field == "entry":
                a["edition_entries"][1]["entries"].pop()
            elif field == "identity":
                a["clubs"][0]["team_id"] = "wrong"
            elif field == "source":
                a["edition_entries"][0]["sources"].pop()
            else:
                a["clubs"][3]["classification"] = "TOP2"
            data[6] = {**data[6],"china_continental_review":a}
            data[8] = {**data[8],"china_continental_review":a}
            self.assertFalse(self.dossier("Shanghai Port", datasets=data)["certified"])
            self.assertIsNone(self.dossier("Henan", datasets=data)["ordinary_opponent_profile"])

    def test_modified_live_dossier_fails_closed(self):
        a = self.datasets[6]["china_continental_review"]
        for field in ("market","rank","hold","identity"):
            data = list(self.datasets)
            data[6] = {**data[6],"china_continental_review":{}}
            d = self.dossier("Shanghai Port",datasets=data)
            if field == "market":
                d["season_market_comparisons"][0]["eur_m"] = -1
            elif field == "rank":
                d["secondary_final_observations"][0]["rank"] = 3
            elif field == "hold":
                d["automatic_opponent_decision_hold"] = True
            else:
                d["club"] = "Shanghai Shenhua"
            self.assertIsNone(review.verify(d,a,review.DATE,top=True))
