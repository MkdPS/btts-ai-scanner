import copy
import unittest
from datetime import datetime, timezone
from experiments.academy.structural_coverage_v3 import build
from experiments.academy import opponent_profiles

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
            self.assertTrue(opponent_profiles.bound(d,review.LEAGUE,tid,"2026"))
            self.assertFalse(opponent_profiles.bound(d,review.LEAGUE,tid,"2026/2027"))
            self.assertFalse(opponent_profiles.bound(d,review.LEAGUE,"wrong","2026"))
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

    def test_calendar_season_provider_coverage(self):
        now = datetime(2026,12,29,12,tzinfo=timezone.utc)
        teams = {spec[0]:{"team_name":name} for name,spec in review.SPECS.items()}
        scope = {"rows":[{"country":"CN","division":1,"provider_id":review.LEAGUE,
                          "status":"provider_candidate_with_matches"}]}
        cache = {"generated_at":now.isoformat(),"leagues":{review.LEAGUE:{
            "league_id":review.LEAGUE,"season":"2026","teams":teams}}}
        r = build(scope,cache,now,self.datasets)
        self.assertEqual((r["certified_clubs"],r["documented_opponents"],r["resolved_profiles"]),(1,2,3))
        self.assertFalse(r["production_activation"])

    def test_exact_documentary_entries_for_unclassified_clubs(self):
        a=self.datasets[6]["china_continental_review"]
        p=review.observed_entry_evidence(a,"CN",1,review.LEAGUE,"t_498hvg",
                                        "Shandong Taishan",review.SEASON,review.DATE)
        self.assertEqual(p["league_title_years"],[1999,2006,2008,2010,2021])
        self.assertEqual([x["entry"] for x in p["observed_entries"]],
                         ["AFC_CL","AFC_CL","AFC_CLE_WITHDRAWN_DURING_PLAY"])
        self.assertFalse(p["admission_use"])
        self.assertIsNone(review.observed_entry_evidence(a,"CN",1,review.LEAGUE,"wrong",
                                                         "Shandong Taishan",review.SEASON,review.DATE))
        self.assertIsNone(review.observed_entry_evidence(a,"CN",1,review.LEAGUE,"t_498hvg",
                                                         "Shandong Taishan","2026/2027",review.DATE))
        altered=copy.deepcopy(a)
        altered["edition_entries"][0]["sources"].pop()
        self.assertIsNone(review.observed_entry_evidence(altered,"CN",1,review.LEAGUE,"t_498hvg",
                                                         "Shandong Taishan",review.SEASON,review.DATE))
