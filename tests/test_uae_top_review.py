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

    def test_archived_entries_visible_without_classifying(self):
        now=datetime(2026,12,30,12,tzinfo=timezone.utc)
        teams={review.SPECS[name][0]:{"team_name":name} for name in ("Al Jazira","Al Wahda","Sharjah")}
        scope={"rows":[dict(country="AE",division=1,provider_id=review.LEAGUE,status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{review.LEAGUE:dict(league_id=review.LEAGUE,season=review.SEASON,teams=teams)}}
        r=build(scope,cache,now,self.data)
        queue={x["club"]:x for x in r["priority_review_queue"]}
        clubs={x["club"]:x for x in r["leagues"][0]["clubs"]}
        for club,entries in {"Al Jazira":["AFC_CL"],"Al Wahda":["AFC_CL","AFC_CLE"],
                             "Sharjah":["AFC_CL","AFC_CL","AFC_CL","AFC_CL2","AFC_CLE"]}.items():
            proof=clubs[club]["archived_afc_entry_evidence"]
            self.assertEqual([x["entry"] for x in proof["observed_entries"]],entries)
            self.assertFalse(proof["admission_use"])
        self.assertEqual(set(queue),{"Al Jazira"})
        self.assertEqual(r["resolved_profiles"],2)
        self.assertFalse(r["production_activation"])

    def test_entry_evidence_requires_exact_identity_and_archive(self):
        registry=copy.deepcopy(self.data[6]["uae_top_review"])
        def observed(tid="t_2Z0zC5", cutoff=review.DATE, season=review.SEASON):
            return review.observed_entry_evidence(registry,"AE",1,review.LEAGUE,tid,"Sharjah",season,cutoff)
        self.assertIsNotNone(observed())
        self.assertIsNone(observed(tid="wrong"))
        self.assertIsNone(observed(cutoff="2026-12-28"))
        self.assertIsNone(observed(season="2025/2026"))
        registry["entries"]["edition_entries"][0]["sources"].pop()
        self.assertIsNone(observed())

    def test_exact_user_approved_wasl_certification(self):
        d=self.dossier("Al Wasl",review.WASL_DATE)
        self.assertEqual(d["certified_level"],"TOP4")
        self.assertTrue(individual_certification.bound(d,review.LEAGUE,"t_4VQf4g"))
        self.assertFalse(individual_certification.bound(d,review.LEAGUE,"t_0RxCtA"))
        c=d["individual_certification"]
        self.assertEqual(c["historical_title_evidence"]["titles"],8)
        self.assertEqual(c["afc_first_tier_main_stage_years"],[2024])
        self.assertEqual(c["afc_second_tier_main_stage_years"],[2025])
        self.assertEqual(c["decision_authority"],"explicit_user_approval")
        self.assertFalse(self.dossier("Al Wasl","2026-12-29")["certified"])

    def test_wasl_corrupted_evidence_fails_closed(self):
        for mutation in ("market","older","entry"):
            data=list(self.data)
            a=copy.deepcopy(data[6]["uae_top_review"])
            row=next(x for x in a["entries"]["clubs"] if x["club"]=="Al Wasl")
            if mutation=="market":
                row["market_comparisons"][0][1]=4
            elif mutation=="older":
                row["older_history"][3]["rank"]=8
            else:
                row["continental_entries"].pop()
            data[6]={**data[6],"uae_top_review":a}
            self.assertFalse(self.dossier("Al Wasl",review.WASL_DATE,data)["certified"])

    def test_explicit_user_top3_exceptions_only(self):
        for name,tid,first,second in [("Sharjah","t_2Z0zC5",[2021,2022,2023,2025],[2024]),
                                      ("Al Wahda","t_3yzTAy",[2021,2025],[])]:
            d=self.dossier(name,review.WASL_DATE)
            self.assertEqual(d["certified_level"],"TOP3")
            c=d["individual_certification"]
            self.assertTrue(c["historical_exception"])
            self.assertEqual(c["decision_authority"],"explicit_user_approval")
            self.assertEqual(c["afc_first_tier_main_stage_years"],first)
            self.assertEqual(c["afc_second_tier_main_stage_years"],second)
            self.assertEqual(c["historical_title_evidence"]["scope"],"professional_era")
            self.assertTrue(individual_certification.bound(d,review.LEAGUE,tid))
            self.assertFalse(individual_certification.bound(d,review.LEAGUE,"wrong"))
            self.assertFalse(self.dossier(name,"2026-12-29")["certified"])
        self.assertFalse(self.dossier("Al Jazira",review.WASL_DATE)["certified"])

    def test_top3_exception_requires_exact_approval_and_archive(self):
        for name in ("Sharjah","Al Wahda"):
            d=self.dossier(name,review.WASL_DATE)
            d["certified"]=False
            d["recorded_decision"]=dict(d["recorded_decision"],historical_exception=False)
            self.assertIsNone(review.verify_user_review(d,self.data[6]["uae_top_review"],review.WASL_DATE))
            data=list(self.data)
            a=copy.deepcopy(data[6]["uae_top_review"])
            row=next(x for x in a["entries"]["clubs"] if x["club"]==name)
            row["five_year_ranks"][0][1]=1
            data[6]={**data[6],"uae_top_review":a}
            self.assertFalse(self.dossier(name,review.WASL_DATE,data)["certified"])
