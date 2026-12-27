import unittest
from datetime import datetime, timezone, timedelta
from experiments.academy.structural_coverage_v3 import build, recurrence
from experiments.academy.structural_dossiers_v3 import load, dossier, ROOT

NOW=datetime(2026,12,26,22,tzinfo=timezone.utc)

class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.scope={"rows":[dict(country="CH",division=1,provider_id="L",status="provider_candidate_with_matches"),
                            dict(country="CH",division=2,provider_id="X",status="excluded_by_user"),
                            dict(country="PT",division=2,provider_id=None,status="hold_user_conditional_exclusion")]}
        self.cache={"generated_at":NOW.isoformat(),"leagues":{"L":{"league_id":"L","season":"2026/2027",
                    "teams":{"H":{"team_name":"Basel"},"A":{"team_name":"Young Boys"}}}}}
        self.datasets=load()

    def test_expert_coverage_is_bound_and_not_data_certification(self):
        now=datetime(2026,12,27,22,tzinfo=timezone.utc)
        scope={"rows":[dict(country="FR",division=1,provider_id="l_3FJFUl",status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{"l_3FJFUl":{"league_id":"l_3FJFUl","season":"2026/2027",
            "teams":{"t_13gLEF":{"team_name":"Monaco"},"t_3t6spd":{"team_name":"Toulouse"},"wrong":{"team_name":"Nice"}}}}}
        r=build(scope,cache,now,self.datasets)
        self.assertEqual(r["expert_validated_clubs"],2)
        self.assertEqual(r["certified_clubs"],0)
        self.assertEqual(r["documented_opponents"],0)
        self.assertFalse(r["production_activation"])
        clubs={c["club"]:c for c in r["leagues"][0]["clubs"]}
        self.assertEqual(clubs["Toulouse"]["user_expert_validation"]["expert_classification"],"HORS_TOP")
        self.assertIsNone(clubs["Nice"]["user_expert_validation"])
        self.assertNotIn("Toulouse",[x["club"] for x in r["priority_review_queue"]])

    def test_scoped_roster_and_decisions_not_certifications(self):
        r=build(self.scope,self.cache,NOW,self.datasets)
        self.assertEqual(r["summary"]["observed_clubs"],2)
        self.assertEqual(r["summary"]["scope_leagues"],2)
        self.assertEqual(r["summary"]["coverage"]["approved_decisions"],2)
        self.assertEqual(r["certified_clubs"],0)
        self.assertFalse(r["production_activation"])
        self.assertTrue(any(x["club"]=="Sparta Prague" for x in r["approved_decisions_not_in_observed_roster"]))
        self.assertTrue(all(not c["certified"] for c in r["leagues"][0]["clubs"]))

    def test_duplicate_alias_and_stale_fail_closed(self):
        self.cache["leagues"]["L"]["teams"]["D"]={"team_name":"FC Basel"}
        r=build(self.scope,self.cache,NOW,self.datasets)
        self.assertEqual(r["summary"]["coverage"]["identities_resolved"],1)
        self.cache["generated_at"]=(NOW-timedelta(days=1)).isoformat()
        self.assertEqual(build(self.scope,self.cache,NOW,self.datasets)["status"],"unavailable")

    def test_complete_recurrence_not_mixed_stages(self):
        rows=[dict(season=y,stage="regular_season",source_type="official_final_table",rank=2)
              for y in range(2021,2026)]
        d=dict(expected_seasons=list(range(2021,2026)),sporting_observations=rows)
        self.assertEqual(recurrence(d)[0]["top_two"],5)
        rows[0]["stage"]="regular_stage"
        self.assertEqual(recurrence(d),[])
        rows[0]["stage"]="regular_season"
        rows.append(rows[0].copy())
        self.assertEqual(recurrence(d),[])

    def test_existing_uefa_partial_evidence_scoped(self):
        d=dossier("CH",1,"Young Boys","2026/2027","2026-12-26",self.datasets)
        rows=d["sporting_context_observations"]
        self.assertEqual({r["season_start"] for r in rows if r["competition"]=="UCL"},{2021,2023,2024})
        self.assertTrue(any(r["status"]=="historical_title_total" and r["titles"]==17 for r in rows))
        self.assertFalse(d["certified"])
        self.assertEqual(dossier("CH",2,"Young Boys","2026/2027","2026-12-26",self.datasets)["sporting_context_observations"],[])
        self.assertEqual(dossier("CH",1,"Young Boys","2026/2027","2026-12-21",self.datasets)["sporting_context_observations"],[])
        porto=dossier("PT",1,"Porto","2026/2027","2026-12-26",self.datasets)
        self.assertEqual({r["season_start"] for r in porto["sporting_context_observations"] if r["competition"]=="UEL"},{2021,2024,2025})

    def test_priority_crosswalk_recovers_historical_ranks(self):
        for country,club in (("PT","Benfica"),("PT","Braga"),("PT","Vitória de Guimarães"),
                             ("CH","St. Gallen"),("CH","Lugano"),("CH","Servette")):
            d=dossier(country,1,club,"2026/2027","2026-12-26",self.datasets)
            self.assertEqual(len(d["seasons_with_single_rank_observation"]),5)
            self.assertFalse(d["certified"])
        # Clubs with similar names must remain distinct.
        for country,club in (("PT","Académico Viseu"),("CH","FC Stade Lausanne-Ouchy")):
            d=dossier(country,1,club,"2026/2027","2026-12-26",self.datasets)
            self.assertLess(len(d["seasons_with_single_rank_observation"]),5)
        self.assertEqual(dossier("CH",2,"Lausanne","2026/2027","2026-12-26",self.datasets)["sporting_context_observations"],[])

    def test_basel_and_anderlecht_uefa_history_scoped_and_not_certified(self):
        for country,club,level in (("CH","Basel","TOP2"),("BE","Anderlecht","TOP3")):
            d=dossier(country,1,club,"2026/2027","2026-12-26",self.datasets)
            rows=d["sporting_context_observations"]
            self.assertEqual(len([r for r in rows if r["archive"]=="priority-uefa-club-history-2026-12-26.json"]),5)
            self.assertEqual(d["user_approved_level"],level)
            self.assertFalse(d["certified"])
        d=dossier("CH",1,"Basel","2026/2027","2026-12-25",self.datasets)
        self.assertFalse(any(r["archive"]=="priority-uefa-club-history-2026-12-26.json" for r in d["sporting_context_observations"]))

    def test_documented_opponents_close_only_bound_profiles(self):
        now=datetime(2026,12,27,10,tzinfo=timezone.utc)
        scope={"rows":[dict(country="CH",division=1,provider_id="l_4d6Bwl",status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{"l_4d6Bwl":{"league_id":"l_4d6Bwl","season":"2026/2027",
            "teams":{"t_0mQK0a":{"team_name":"St. Gallen"},"t_4BMKXx":{"team_name":"Young Boys"},
                     "wrong":{"team_name":"Servette"}}}}}
        r=build(scope,cache,now,self.datasets)
        self.assertEqual((r["certified_clubs"],r["documented_opponents"],r["resolved_profiles"]),(1,1,2))
        club={c["club"]:c for c in r["leagues"][0]["clubs"]}
        self.assertEqual(club["St. Gallen"]["status"],"documented_opponent")
        self.assertFalse(club["St. Gallen"]["certified"])
        self.assertIsNone(club["St. Gallen"]["certified_level"])
        self.assertEqual(club["St. Gallen"]["structural_pending"],[])
        self.assertEqual(club["Servette"]["structural_pending"],["provider_identity_binding"])
        self.assertEqual([x["club"] for x in r["priority_review_queue"]],["Servette"])
        self.assertFalse(r["production_activation"])
