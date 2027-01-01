import unittest
from datetime import datetime, timezone
from experiments.academy.structural_dossiers_v3 import dossier, enrich, load
from experiments.academy.automated_structural_screen import screen
from experiments.academy.market_evidence_import import collect


def row(year, name="FC Basel", rank=2, stage="final"):
    return {"season_start":year, "stage":stage, "source_url":"https://example.org/table",
            "source_type":"official_final_table", "rows":[{"club":name,"rank":rank}]}


class StructuralDossierTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,26,12,tzinfo=timezone.utc)
        self.history={("CH",1):[("archive.json","2026-12-21",row(y)) for y in range(2021,2026)]}
        self.decisions=[dict(country="CH",club="Basel",division=1,top=2,status="user_approved",
                             certified=False,eligible_for_activation=False)]
        self.market=[dict(league="Switzerland", date="2026-01-01", url="https://www.transfermarkt.com/",
                          archive="market.json", source_domain_valid=True,
                          observations=[dict(club="FC Basel",eur_m=40.0)])]
        self.data=(self.history,self.decisions,self.market)

    def test_levante_user_hors_top_is_d1_season_bound_and_not_certified(self):
        datasets = load()
        season = "2026/2027"
        club = "Levante"
        approved = dossier("ES", 1, club, season, "2027-01-01", datasets)
        self.assertEqual(approved["user_expert_validation"]["expert_classification"], "HORS_TOP")
        self.assertEqual(approved["user_expert_validation"]["team_id"], "t_0NnBSa")
        self.assertEqual(approved["user_expert_validation"]["league_id"], "l_0ErfuF")
        self.assertIsNone(approved["user_approved_level"])
        self.assertFalse(approved["certified"])
        self.assertIsNone(approved["certified_level"])
        for division, check_season, cutoff in ((2, season, "2027-01-01"),
                                               (1, season, "2026-12-31"),
                                               (1, "2027/2028", "2027-08-01")):
            rejected = dossier("ES", division, club, check_season, cutoff, datasets)
            self.assertIsNone(rejected["user_expert_validation"])

    def test_wolves_user_top1_is_d2_season_bound_and_not_match_admission(self):
        datasets = load()
        club = "Wolverhampton Wanderers"
        approved = dossier("EN", 2, club, "2026/2027", "2027-01-01", datasets)
        self.assertEqual(approved["user_approved_level"], "TOP1")
        self.assertEqual(approved["user_expert_validation"]["team_id"], "t_18kSmS")
        self.assertEqual(approved["user_expert_validation"]["league_id"], "l_4DWyTT")
        self.assertFalse(approved["certified"])
        self.assertIsNone(approved["certified_level"])
        for division, season, cutoff in ((1, "2026/2027", "2027-01-01"),
                                        (2, "2026/2027", "2026-12-31"),
                                        (2, "2027/2028", "2027-08-01")):
            rejected = dossier("EN", division, club, season, cutoff, datasets)
            self.assertIsNone(rejected["user_approved_level"])
            self.assertIsNone(rejected["user_expert_validation"])
        league = "l_4DWyTT"
        identity = dict(league_id=league, season="2026/2027", home_team_id="t_4KTkpO", away_team_id="t_18kSmS")
        row = dict(method="ldem", side="away", division=2, match_id="m_test_wolves",
                   kickoff_datetime_utc="2027-01-02T12:30:00+00:00", home_team="Millwall", away_team=club,
                   research_identity=identity, missing=["approved_structural_levels", "stake"])
        cache = {"leagues": {league: {"teams": {"t_4KTkpO": {"team_name": "Millwall"},
                                                "t_18kSmS": {"team_name": club}}}}}
        scope = {"rows": [dict(provider_id=league, country="EN", division=2, status="provider_candidate_with_matches")]}
        enrich({"status": "fresh", "rows": [row]}, cache, scope,
               datetime(2027, 1, 1, 12, tzinfo=timezone.utc), datasets=datasets,
               registry={"schema": "academy-structural-evidence-v1", "records": []})
        self.assertEqual(row["structural_dossiers"]["away"]["user_approved_level"], "TOP1")
        self.assertFalse(row["structural_admission"])
        self.assertIn("approved_structural_levels", row["missing"])
        self.assertIn("stake", row["missing"])

    def test_user_expert_batch_is_separate_and_blocks_non_top_target(self):
        datasets=load()
        now=datetime(2026,12,27,22,tzinfo=timezone.utc)
        for country,club,level in (("FR","Monaco","TOP3"),("FR","Nice","TOP4"),
                ("FR","Toulouse","HORS_TOP"),("ES","Valencia","HORS_TOP"),
                ("SC","Dundee United","HORS_TOP"),("SC","Kilmarnock","HORS_TOP"),
                ("PT","Santa Clara","HORS_TOP"),("PT","Famalicão","HORS_TOP")):
            d=dossier(country,1,club,"2026/2027","2026-12-27",datasets)
            self.assertEqual(d["user_expert_validation"]["expert_classification"],level)
            self.assertFalse(d["certified"])
            self.assertIsNone(dossier(country,1,club,"2026/2027","2026-12-26",datasets)["user_expert_validation"])
            self.assertIsNone(dossier(country,2,club,"2026/2027","2026-12-27",datasets)["user_expert_validation"])
        identity=dict(league_id="l_3FJFUl",season="2026/2027",home_team_id="t_3t6spd",away_team_id="t_13gLEF")
        row=dict(method="team_goal",side="home",match_id="m",kickoff_datetime_utc="2027-01-02T12:00:00+00:00",
                 home_team="Toulouse",away_team="Monaco",research_identity=identity,missing=["approved_structural_levels"])
        cache={"leagues":{"l_3FJFUl":{"teams":{"t_3t6spd":{"team_name":"Toulouse"},"t_13gLEF":{"team_name":"Monaco"}}}}}
        scope={"rows":[dict(provider_id="l_3FJFUl",country="FR",division=1,status="provider_candidate_with_matches")]}
        enrich(dict(status="fresh",rows=[row]),cache,scope,now,datasets,{"schema":"academy-structural-evidence-v1","records":[]})
        self.assertEqual(row["structural_status"],"user_approved_level_ineligible")
        self.assertFalse(row["structural_admission"])
        self.assertIn("approved_structural_levels",row["missing"])

    def test_expert_documented_disparity_not_match_admission(self):
        from experiments.academy.context_v3 import disparity
        from experiments.academy.admission_v3 import decide,FACTS,PROTOCOL
        import copy
        now=datetime(2026,12,27,22,tzinfo=timezone.utc)
        ident=dict(league_id="l_3FJFUl",season="2026/2027",home_team_id="t_13gLEF",away_team_id="t_0QUJ2Y")
        r=dict(method="team_goal",side="home",division=1,match_id="m",kickoff_datetime_utc="2027-01-02T12:00:00+00:00",
               home_team="Monaco",away_team="Nice",research_identity=ident,missing=["approved_structural_levels","relative_strength","stake"],
               flags=dict.fromkeys(FACTS["team_goal"],True))
        cache={"leagues":{"l_3FJFUl":{"teams":{"t_13gLEF":{"team_name":"Monaco"},"t_0QUJ2Y":{"team_name":"Nice"}}}}}
        scope={"rows":[dict(provider_id="l_3FJFUl",country="FR",division=1,status="provider_candidate_with_matches")]}
        enrich(dict(status="fresh",rows=[r]),cache,scope,now,load(),{"schema":"academy-structural-evidence-v1","records":[]})
        self.assertEqual(r["structural_status"],"structural_expert_documented")
        self.assertTrue(r["structural_admission"])
        self.assertTrue(disparity(r)["decision"])
        self.assertEqual(disparity(r)["classification_basis"]["target_basis"],"expert")
        self.assertEqual(len(disparity(r)["comparison"]),5)
        self.assertFalse(r["structural_dossiers"]["home"]["certified"])
        self.assertIn("stake",r["missing"])
        for edit in ("binding","missing_market","missing_finals","rank_conflict","insufficient_superiority"):
            bad=copy.deepcopy(r); d=bad["structural_dossiers"]["away"]
            if edit=="binding":d["team_id"]="wrong"
            if edit=="missing_market":d["comparable_season_market_years"].pop()
            if edit=="missing_finals":d["secondary_final_observations"].pop()
            if edit=="rank_conflict":d["official_final_observations"].append(d["secondary_final_observations"][0])
            if edit=="insufficient_superiority":
                for obs in d["secondary_final_observations"][:2]:obs["rank"]=1
            self.assertIsNone(disparity(bad)["decision"],edit)
        # Reversed TOP4 away remains ineligible; no fixture automatically selected.
        self.assertIsNone(disparity(dict(r,side="away"))["decision"])
        self.assertFalse(decide(r,{},now))

    def test_d2_opponent_exception_four_joint_d1_seasons_only(self):
        from experiments.academy.context_v3 import disparity
        from copy import deepcopy
        now=datetime(2026,12,27,22,tzinfo=timezone.utc)
        ident=dict(league_id="l_1LMdEO",season="2026/2027",home_team_id="t_1MaGFI",away_team_id="t_3k7Fcc")
        r=dict(method="team_goal",side="away",division=1,match_id="m",kickoff_datetime_utc="2026-12-30T19:45:00+00:00",
               home_team="Dundee United",away_team="Celtic",research_identity=ident,missing=["approved_structural_levels","relative_strength","stake"])
        cache={"leagues":{"l_1LMdEO":{"teams":{"t_1MaGFI":{"team_name":"Dundee United"},"t_3k7Fcc":{"team_name":"Celtic"}}}}}
        scope={"rows":[dict(provider_id="l_1LMdEO",country="SC",division=1,status="provider_candidate_with_matches")]}
        enrich(dict(status="fresh",rows=[r]),cache,scope,now,load(),{"schema":"academy-structural-evidence-v1","records":[]})
        self.assertTrue(r["structural_admission"])
        proof=disparity(r)
        self.assertTrue(proof["decision"])
        self.assertEqual(proof["classification_basis"]["opponent_d2_season"],2023)
        self.assertEqual([x["season"] for x in proof["comparison"]],[2021,2022,2024,2025])
        self.assertFalse(r["structural_dossiers"]["home"]["certified"])
        self.assertIn("stake",r["missing"])
        for case in ("ldem","no_d2_proof","missing_rank","not_superior","wrong_id","missing_market","missing_path"):
            bad=deepcopy(r);d=bad["structural_dossiers"]["home"]
            if case=="ldem":bad["method"]="ldem"
            if case=="no_d2_proof":d["historical_division_path"][2]["division"]=1
            if case=="missing_rank":d["secondary_final_observations"].pop()
            if case=="not_superior":d["secondary_final_observations"][0]["rank"]=1
            if case=="wrong_id":d["team_id"]="wrong"
            if case=="missing_market":d["season_market_comparisons"].pop()
            if case=="missing_path":d["historical_division_path"].pop()
            self.assertIsNone(disparity(bad)["decision"],case)

    def test_strict_d2_expert_path_requires_five_same_division_seasons(self):
        from copy import deepcopy
        from experiments.academy.structural_dossiers_v3 import expert_match_levels, expert_documented_level
        from experiments.academy.context_v3 import disparity
        from experiments.academy.admission_v3 import decide
        years = list(range(2021, 2026))
        ident = dict(league_id="L", season="2026/2027", home_team_id="H", away_team_id="A")
        def proof(name, team, final_rank, market_rank, value):
            finals = [dict(season=y, club=name, rank=final_rank, stage="overall_final",
                           source_url="https://example.org/finals") for y in years]
            # Test a mixed official/secondary final archive, with no duplicate season.
            return dict(club=name, country="ES", division=2, league_id="L", team_id=team,
                        season="2026/2027", expected_seasons=years[:], final_rank_market_review_ready=True,
                        comparable_season_market_years=years[:], documented_other_division_years=[],
                        official_final_observations=finals[:2], secondary_final_observations=finals[2:],
                        historical_division_path=[dict(season_start=y, division=2, club=name,
                            evidence=dict(source_type="secondary_final_table", source_url="https://example.org/finals")) for y in years],
                        season_market_comparisons=[dict(season_start=y, rank_min=market_rank, rank_max=market_rank,
                            eur_m=value, comparison_clubs=22, effective_date=None, historical_roster_matches_archive=True,
                            source_url="https://www.transfermarkt.com/") for y in years], certified=False)
        top = proof("Synthetic TOP", "A", 3, 2, 40)
        top.update(user_approved_level="TOP2", user_expert_validation=dict(expert_classification="TOP2",
                   league_id="L", team_id="A", season="2026/2027"))
        ordinary = proof("Synthetic ordinary", "H", 13, 15, 10)
        ordinary.update(ordinary_opponent_profile=dict(league_id="L", team_id="H", season="2026/2027",
                        classification="HORS_TOP", weak_opponent_automatically=False))
        row = dict(method="ldem", division=2, side="away", research_identity=ident,
                   structural_dossiers=dict(home=ordinary, away=top), structural_admission=True,
                   structural_admission_basis="expert_with_five_season_evidence", missing=["stake"])
        self.assertEqual(expert_documented_level(top, ident, "away"), "TOP2")
        self.assertEqual(expert_match_levels(row)["opponent_level"], "HORS_TOP")
        self.assertTrue(disparity(row)["decision"])
        self.assertEqual(len(disparity(row)["comparison"]), 5)
        self.assertTrue(disparity(dict(row, method="team_goal"))["decision"])
        self.assertFalse(decide(row, {}, datetime(2027, 1, 1, 12, tzinfo=timezone.utc)))
        for case in ("mixed_divisions", "missing_path", "duplicate_final", "missing_market",
                     "weak_disparity", "wrong_binding", "unapproved", "top3_away", "wrong_division"):
            bad = deepcopy(row); target = bad["structural_dossiers"]["away"]
            if case == "mixed_divisions": target["historical_division_path"][0]["division"] = 1
            if case == "missing_path": target["historical_division_path"].pop()
            if case == "duplicate_final": target["secondary_final_observations"].append(target["official_final_observations"][0])
            if case == "missing_market": target["season_market_comparisons"].pop()
            if case == "weak_disparity":
                for m in target["season_market_comparisons"][:2]: m.update(rank_min=17, rank_max=17)
            if case == "wrong_binding": target["user_expert_validation"]["team_id"] = "wrong"
            if case == "unapproved": target["user_expert_validation"] = None
            if case == "top3_away":
                target["user_expert_validation"]["expert_classification"] = target["user_approved_level"] = "TOP3"
            if case == "wrong_division": bad["division"] = 1
            self.assertIsNone(disparity(bad)["decision"], case)

    def test_exact_alias_and_separate_evidence(self):
        d=dossier("CH",1,"Basel","2026/2027","2026-12-26",self.data)
        self.assertEqual(d["user_approved_level"],"TOP2")
        self.assertEqual(len(d["seasons_with_single_rank_observation"]),5)
        self.assertEqual(len(d["market_observations"]),1)
        self.assertEqual(d["missing_verified_relative_market_seasons"],list(range(2021,2026)))
        self.assertFalse(d["certified"])
        self.assertIsNone(d["certified_level"])

    def test_no_fuzzy_or_cross_division_match(self):
        for country, division, name in (("CH",2,"Basel"),("CH",1,"Basel II"),("BE",1,"Basel")):
            d=dossier(country,division,name,"2026/2027","2026-12-26",self.data)
            self.assertIsNone(d["user_approved_level"])
            self.assertEqual(d["sporting_observations"],[])
            self.assertEqual(d["market_observations"],[])

    def test_cutoff_and_distinct_stages(self):
        d=dossier("CH",1,"Basel","2026/2027","2026-12-20",self.data)
        self.assertIsNone(d["user_approved_level"])
        self.assertEqual(d["sporting_observations"],[])
        self.history[("CH",1)].append(("archive.json","2026-12-21",row(2024,stage="regular")))
        d=dossier("CH",1,"Basel","2026/2027","2026-12-26",self.data)
        self.assertIn(2024,d["missing_or_ambiguous_rank_seasons"])
        self.assertEqual(len(d["sporting_observations"]),6)

    def test_market_future_missing_dates_never_certify(self):
        self.market[0]["date"]="2027-01-01"
        d=dossier("CH",1,"Basel","2026/2027","2026-12-26",self.data)
        self.assertEqual(d["market_observations"],[])
        self.market[0]["date"]=None
        d=dossier("CH",1,"Basel","2026/2027","2026-12-26",self.data)
        self.assertEqual(len(d["market_observations"]),1)
        self.assertEqual(d["verified_relative_market_seasons"],[])

    def test_integrated_enrichment_approved_top3_away_blocked(self):
        self.decisions[0]["top"]=3
        identity=dict(league_id="L",season="2026/2027",home_team_id="H",away_team_id="A")
        r=dict(method="ldem",side="away",match_id="m",kickoff_datetime_utc="2026-12-27T12:00:00+00:00",
               home_team="Other",away_team="Basel",research_identity=identity)
        report=dict(status="fresh",rows=[r],production_selections=0)
        cache={"leagues":{"L":{"teams":{"H":{"team_name":"Other"},"A":{"team_name":"Basel"}}}}}
        scope={"rows":[dict(provider_id="L",country="CH",division=1,status="provider_candidate_with_matches")]}
        registry={"schema":"academy-structural-evidence-v1","records":[]}
        enrich(report,cache,scope,self.now,self.data,registry)
        self.assertEqual(r["structural_status"],"user_approved_level_ineligible")
        self.assertFalse(r["structural_admission"])
        self.assertEqual(report["structural_review"]["unique_clubs"],2)
        self.assertEqual(report["production_selections"],0)

    def test_recent_opponents_certified_only_and_not_admission(self):
        from unittest.mock import patch
        identity=dict(league_id="L",season="2026/2027",home_team_id="H",away_team_id="A")
        games=[dict(match_id="1",opponent_id="T",opponent_name="Top"),
               dict(match_id="2",opponent_id="O",opponent_name="Ordinary"),
               dict(match_id="3",opponent_id="U",opponent_name="Unknown"),
               dict(match_id="4",opponent_id="T",opponent_name="Wrong name")]
        r=dict(method="team_goal",side="home",match_id="m",kickoff_datetime_utc="2026-12-27T12:00:00+00:00",
               home_team="Home",away_team="Away",research_identity=identity,
               history_evidence={"home":{"last_five":{"matches":games},"venue_last_five":{"matches":[games[0]]}}})
        report=dict(status="fresh",rows=[r],production_selections=0)
        cache={"leagues":{"L":{"teams":{k:{"team_name":v} for k,v in
            {"H":"Home","A":"Away","T":"Top","O":"Ordinary","U":"Unknown"}.items()}}}}
        scope={"rows":[dict(provider_id="L",country="CH",division=1,status="provider_candidate_with_matches")]}
        def fake(country,division,name,season,cutoff,datasets):
            return dict(club=name,certified=name=="Top",certified_level="TOP2" if name=="Top" else None,
                        ordinary_opponent_profile={"profile":"ordinary"} if name=="Ordinary" else None,
                        user_approved_level="TOP1" if name=="Unknown" else None,
                        market_observations=[],seasons_with_single_rank_observation=[])
        with patch("experiments.academy.structural_dossiers_v3.dossier",side_effect=fake), \
             patch("experiments.academy.structural_dossiers_v3.individual_certification.bound",return_value=True), \
             patch("experiments.academy.structural_dossiers_v3.opponent_profiles.bound",return_value=True):
            enrich(report,cache,scope,self.now,self.data,{"records":[]})
        self.assertEqual([g["opponent_structure"]["status"] for g in games],
                         ["certified_top","documented_ordinary","unknown","unknown"])
        self.assertEqual(games[0]["opponent_structure"]["level"],"TOP2")
        self.assertEqual(report["recent_opposition_coverage"],{"certified_top":1,"documented_ordinary":1,"unknown":2})
        self.assertEqual(report["structural_review"]["unique_clubs"],2)
        self.assertFalse(r["structural_admission"])
        self.assertEqual(report["production_selections"],0)

    def test_user_expert_recent_opponent_requires_full_comparative_evidence(self):
        league="l_3FJFUl"; season="2026/2027"
        names={"t_13gLEF":"Monaco","t_0QUJ2Y":"Nice","other":"Auxerre"}
        ids=dict(league_id=league,season=season,home_team_id="t_13gLEF",away_team_id="other")
        games=[dict(match_id="m1",opponent_id="t_0QUJ2Y",opponent_name="Nice"),
               dict(match_id="m2",opponent_id="t_0QUJ2Y",opponent_name="Wrong name")]
        r=dict(method="team_goal",side="home",match_id="m",kickoff_datetime_utc="2026-12-27T18:00:00Z",
            home_team="Monaco",away_team="Auxerre",research_identity=ids,missing=["approved_structural_levels"],
            history_evidence={"home":{"last_five":{"matches":games}}})
        report=dict(status="fresh",rows=[r],production_selections=0)
        cache={"leagues":{league:{"teams":{k:{"team_name":v} for k,v in names.items()}}}}
        scope={"rows":[dict(provider_id=league,country="FR",division=1,status="provider_candidate_with_matches")]}
        enrich(report,cache,scope,datetime(2026,12,27,12,tzinfo=timezone.utc),load(),{"records":[]})
        self.assertEqual(games[0]["opponent_structure"]["status"],"expert_documented_top")
        self.assertEqual(games[0]["opponent_structure"]["level"],"TOP4")
        self.assertEqual(games[0]["opponent_structure"]["expert_evidence"]["comparative_seasons"],list(range(2021,2026)))
        self.assertEqual(games[1]["opponent_structure"]["status"],"unknown")
        self.assertFalse(r["structural_admission"])
        self.assertEqual(report["production_selections"],0)

    def test_actual_archives_preserve_approved_and_germany(self):
        data=load()
        for country,club,level in (("CH","Young Boys","TOP1"),("CH","Basel","TOP2"),
                ("BE","Anderlecht","TOP3"),("EN","Manchester United","TOP2"),
                ("IT","Juventus","TOP2"),("CZ","Sparta Prague","TOP2")):
            d=dossier(country,1,club,"2026/2027","2026-12-26",data)
            self.assertEqual(d["user_approved_level"],level)
            self.assertFalse(d["certified"])
        germany=[s for s in screen()["leagues"] if s["country"]=="DE"]
        self.assertEqual([s["tables"] for s in germany],[5,5])
        self.assertTrue(any(x["league"]=="A1" for x in collect()["blocks"]))
