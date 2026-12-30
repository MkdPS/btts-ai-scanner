import unittest
from datetime import datetime, timezone, timedelta
from experiments.academy.structural_coverage_v3 import build, recurrence, priority_roster_comparison, d2_review_evidence
from experiments.academy.d1_scope import DOCUMENTARY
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

    def test_priority_official_rosters_are_dated_and_exact(self):
        for country, provider, count in (("CH","l_4d6Bwl",12),("BE","l_2L6d1F",18)):
            teams = {tid: {"team_name": name[0]} for tid, name in DOCUMENTARY[provider]["roster"].items()}
            self.assertIsNone(priority_roster_comparison(country,1,provider,"2026/2027",teams,"2026-12-27"))
            self.assertIsNone(priority_roster_comparison(country,1,provider,"2027/2028",teams,"2026-12-28"))
            scope = {"rows":[dict(country=country,division=1,provider_id=provider,status="provider_candidate_with_matches")]}
            now = datetime(2026,12,28,21,tzinfo=timezone.utc)
            cache = {"generated_at":now.isoformat(),"leagues":{provider:dict(league_id=provider,season="2026/2027",teams=teams)}}
            league = build(scope,cache,now,self.datasets)["leagues"][0]
            comparison = league["official_roster_comparison"]
            self.assertEqual(comparison["status"],"matched_dated_official_roster")
            self.assertEqual(comparison["matched_teams"],count)
            self.assertFalse(comparison["strict_certification"])
            self.assertFalse(league["roster_verified"])
            self.assertFalse(league["certified"])
            self.assertFalse(league["activation"])
            tid = next(iter(teams))
            broken = dict(teams); broken[tid] = {"team_name":"Wrong club"}
            self.assertEqual(priority_roster_comparison(country,1,provider,"2026/2027",broken,"2026-12-28")["mismatched_name_ids"],[tid])
            broken = dict(teams); broken["wrong_id"] = broken.pop(tid)
            mismatch = priority_roster_comparison(country,1,provider,"2026/2027",broken,"2026-12-28")
            self.assertEqual(mismatch["status"],"roster_mismatch")
            self.assertEqual(mismatch["missing_ids"],[tid])
            self.assertEqual(mismatch["unexpected_ids"],["wrong_id"])

    def test_lommel_alias_recovers_five_archived_d2_memberships(self):
        d = dossier("BE",1,"Lommel","2026/2027","2026-12-28",self.datasets)
        self.assertEqual(d["documented_other_division_years"],list(range(2021,2026)))
        self.assertEqual(d["missing_market_years_explained_by_other_division"],list(range(2021,2026)))
        self.assertEqual(d["missing_market_years_unexplained"],[])
        self.assertEqual(d["missing_comparable_season_market_years"],list(range(2021,2026)))
        self.assertFalse(d["certified"])
        self.assertIsNone(d["user_approved_level"])
        self.assertFalse(dossier("BE",1,"Lommel U23","2026/2027","2026-12-28",self.datasets)["historical_division_path"])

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


    def test_d2_documentary_review_keeps_rules_separate_from_facts(self):
        ds = self.datasets
        d = dossier("ES", 2, "Eibar", "2026/2027", "2026-12-30", ds)
        r = d2_review_evidence(d)
        self.assertEqual(r["status"], "five_d2_seasons_ready_for_equivalence_review")
        self.assertEqual([x["final_rank"] for x in r["seasons"]], [3, 5, 3, 9, 8])
        self.assertTrue(all(x["market_source_url"] and x["final_source_url"] for x in r["seasons"]))
        self.assertFalse(r["strict_classification"])
        self.assertTrue(r["rules_and_equivalence_review_required"])
        self.assertTrue(r["current_profile_and_eligibility_review_required"])
        self.assertFalse(d["certified"])
        # Duplicate final evidence is ambiguous, not a basis for promotion.
        d["official_final_observations"].append(d["official_final_observations"][0].copy())
        r = d2_review_evidence(d)
        self.assertEqual(r["status"], "historical_evidence_incomplete")
        self.assertIsNone(r["seasons"][0]["final_rank"])

    def test_d2_market_missing_and_cross_tier_do_not_become_same_division(self):
        d = dossier("EN", 2, "Watford", "2026/2027", "2026-12-30", self.datasets)
        r = d2_review_evidence(d)
        first = r["seasons"][0]
        self.assertEqual(first["division"], 1)
        self.assertEqual(first["status"], "cross_tier_equivalence_required")
        self.assertIsNone(first["market_rank"])
        self.assertFalse(r["strict_classification"])
        self.assertNotEqual(r["status"], "five_d2_seasons_ready_for_equivalence_review")
        # A previous-date report cannot use the 30 December market archive.
        d = dossier("ES", 2, "Eibar", "2026/2027", "2026-12-29", self.datasets)
        self.assertEqual(d2_review_evidence(d)["status"], "historical_evidence_incomplete")

    def test_d2_evidence_report_is_documentary_only(self):
        now = datetime(2026,12,30,9,tzinfo=timezone.utc)
        scope = {"rows":[dict(country="ES",division=2,provider_id="D2",status="provider_candidate_with_matches")]}
        cache = {"generated_at": now.isoformat(), "leagues":{"D2":{"league_id":"D2","season":"2026/2027",
            "teams":{"E":{"team_name":"Eibar"}}}}}
        r = build(scope,cache,now,self.datasets)
        self.assertEqual(r["d2_documentary_review_statuses"],{"five_d2_seasons_ready_for_equivalence_review":1})
        self.assertEqual(r["resolved_profiles"],0)
        self.assertFalse(r["production_activation"])

    def test_priority_facts_reuse_exact_archives_without_classification(self):
        from experiments.academy.structural_coverage_v3 import priority_facts
        d=dossier("AT",1,"LASK","2026/2027","2026-12-30",self.datasets)
        facts=priority_facts(d)
        self.assertEqual([x["final_rank"] for x in facts["seasons"]],[8,3,3,7,1])
        self.assertEqual([x["market_rank"] for x in facts["seasons"]],[[4,4],[3,3],[3,3],[4,4],[4,4]])
        self.assertTrue(all(x["market_source_url"] and x["final_source_url"] for x in facts["seasons"]))
        self.assertFalse(facts["admission_use"])
        self.assertEqual(len(facts["european_entry_coverage"]),5)
        d["secondary_final_observations"].append(d["secondary_final_observations"][0].copy())
        self.assertIsNone(priority_facts(d)["seasons"][0]["final_rank"])
