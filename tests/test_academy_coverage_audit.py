import unittest
from experiments.academy.coverage_audit import build
from experiments.academy.country_sporting_documentary import load_registry, summarize, source_ok, PRIMARY


class CoverageAuditTests(unittest.TestCase):
    def test_inventory_and_sources(self):
        r=build()
        t=r["totals"]
        self.assertEqual((t["countries"],t["leagues"],t["table_count"],t["club_seasons"]),(28,41,210,3468))
        self.assertEqual(t["divisions"],{"1":28,"2":13})
        self.assertEqual(t["official_full_tables"],67)
        self.assertEqual(t["secondary_rank_points_corroborated"],16)
        self.assertEqual(t["secondary_without_full_official_rank_points"],127)
        self.assertTrue(all(l["seasons"]==5 for l in r["leagues"]))
        self.assertTrue(all(not l["production_activated_by_documentary_register"] for l in r["leagues"]))

    def test_technical_scope_is_not_activation(self):
        r=build()
        self.assertEqual(r["totals"]["technical_scope"],{"mapped_d1_review_queue":5,
                         "mapped_d2_review_queue":5,"mapped_d2_documentary_review_only":4,"d2_not_mapped":4,
                         "requires_official_d1_verification":18,"mapped_d1_documentary_review_only":5})
        self.assertTrue(all(l["documentary_strict_classifications"]==0 for l in r["leagues"]))
        self.assertEqual((r["totals"]["research_mapped_leagues"],r["totals"]["strict_integrated_leagues"]),(19,0))
        self.assertTrue(all(l["strict_integration_status"]=="not_certified_in_register" and
                            set(l["strict_method_validation"].values())=={"not_certified_in_register"} for l in r["leagues"]))

    def test_research_priorities_and_archives_are_separate(self):
        r=build()
        self.assertEqual(r["research_worklist"]["counts"],{
                         "priority":2,"queued_for_review":31,"excluded_by_user":8})
        leagues={(l["country"],l["division"]):l for l in r["leagues"]}
        self.assertEqual({k for k,l in leagues.items() if l["research_status"]=="priority"},
                         {("BE",1),("CH",1)})
        self.assertEqual(leagues["CH",2]["research_status"],"excluded_by_user")
        self.assertEqual(leagues["CH",2]["current_roster_review"]["teams"],10)
        pt=leagues["PT",2]
        self.assertEqual(pt["research_status"],"excluded_by_user")
        self.assertEqual(pt["current_roster_review"]["reviewed"],"2026-12-21")
        for country in ("BE","NL","DK"):
            self.assertEqual(leagues[country,2]["research_status"],"excluded_by_user")
        self.assertIsNone(pt["provider_id"])
        self.assertEqual(pt["technical_scope"],"d2_not_mapped")
        self.assertEqual(len(set(pt["current_roster_review"]["official_roster"])),18)
        self.assertEqual(pt["current_roster_review"]["reserve_teams"],3)
        self.assertEqual(pt["current_roster_review"]["alternative_source_candidate"]["status"],"official_public_sample_only")
        for country,teams,expected,verified,invalid in [
                ("BE",18,135,135,0),("CH",12,107,106,1)]:
            league=leagues[country,1]
            roster=league["current_roster_review"]
            self.assertEqual(roster["teams"],teams)
            self.assertEqual(roster["aggregate_validation_status"],"aggregate_matched")
            event=roster["event_review"]
            self.assertEqual((event["provider_expected"],event["provider_verified"],event["provider_invalid"],
                              event["independent_fixture_event_audit"]),(expected,verified,invalid,False))
            self.assertTrue(roster["aggregate_source"])
            if country=="CH":
                self.assertEqual(event["official_witness"]["status"],"documentary_only_provider_cache_not_repaired")
                self.assertEqual([x["minute"] for x in event["official_witness"]["goals"]],[52,56,60])
            self.assertEqual(league["strict_integration_status"],"not_certified_in_register")
            self.assertFalse(league["production_activated_by_documentary_register"])

    def test_provider_intake_excludes_turkish_second_division(self):
        r=build()
        self.assertEqual(r["provider_intake"]["counts"],{
            "catalogue_candidates":33,"candidates_with_matches":31,
            "candidates_flagged_complete_events":28,
            "not_identified_in_cache":8})
        self.assertFalse(any(l["country"]=="TR" and l["division"]==2 for l in r["leagues"]))
        self.assertTrue(any(l["country"]=="TR" and l["division"]==1 for l in r["leagues"]))
        self.assertIn({"country":"TR","division":2,"reason":"user scope; historical rows retained"},r["excluded_from_scope"])

    def test_four_new_d2_rosters_and_danish_accounts(self):
        r=build()
        mapped={l["country"]:l for l in r["leagues"] if l["technical_scope"]=="mapped_d2_documentary_review_only"}
        self.assertEqual({k:v["current_roster_review"]["teams"] for k,v in mapped.items()},{"BE":15,"CH":10,"DK":12,"NL":20})
        self.assertEqual(r["totals"]["finance_observations"],301)
        self.assertEqual(r["totals"]["ambition_notes"],33)
        d=load_registry("DK")
        accounts={f["metric"]:f for f in d["finance"] if f["club"]=="AaB"}
        self.assertEqual(len(accounts),2)
        for f in accounts.values():
            self.assertEqual(f["currency"],"DKK")
            self.assertEqual(f["period_basis"],"calendar_year")
            self.assertEqual([x["fiscal_year"] for x in f["seasons"]],list(range(2021,2026)))
        self.assertEqual(accounts["reported_company_staff_costs"]["seasons"][-1]["amount_dkk"],71649000)
        accounts["net_turnover"]["seasons"][0]["amount_eur"]=0
        with self.assertRaises(ValueError):summarize(d)

    def test_portugal_media_kit_finance_and_provider_discrepancy(self):
        r=build()
        self.assertEqual(r["totals"]["published_media_kit_rows_corroborated"],10)
        league=next(l for l in r["leagues"] if l["country"]=="PT" and l["division"]==1)
        self.assertEqual((league["official_full_tables"],league["secondary_rank_points_corroborated"]),(2,3))
        review=league["current_roster_review"]
        self.assertEqual((review["teams"],review["aggregate_validation_status"]),(18,"known_discrepancy"))
        delta=review["aggregate_discrepancies"][0]
        self.assertEqual((delta["official_matches"],delta["provider_matches"]),(14,13))
        d=load_registry("PT")
        f={x["metric"]:x["seasons"] for x in d["finance"]}
        self.assertEqual([x["amount_eur"] for x in f["operating_revenue_excluding_player_rights"]],
                         [169337000,195797000,176564000,230618000,214400000])
        self.assertEqual(len(f["reported_company_staff_costs"]),4)
        self.assertEqual(len(d["ambition"]),2)
        d["published_media_kit_rows"][0]["goals_for"]+=1
        with self.assertRaises(ValueError):summarize(d)

    def test_netherlands_finance_and_historical_rank_corroboration(self):
        r=build(); league=next(l for l in r["leagues"] if l["country"]=="NL" and l["division"]==1)
        self.assertEqual((league["official_full_tables"],league["secondary_rank_points_corroborated"],league["official_club_season_facts_corroborated"]),(0,1,8))
        self.assertEqual(league["current_roster_review"]["aggregate_validation_status"],"aggregate_matched")
        d=load_registry("NL")
        s=next(s for s in d["seasons"] if (s["season_start"],s["division"])==(2021,1))
        self.assertEqual([x["club"] for x in s["rows"][11:13]],["Groningen","Go Ahead Eagles"])
        f={x["metric"]:x["seasons"] for x in d["finance"] if x["club"]=="PSV Eindhoven"}
        self.assertEqual([x["amount_eur"] for x in f["reported_company_staff_costs"]],[55153000,59779000,77193000,84264000])
        self.assertEqual(f["reported_operating_costs"][-1]["amount_eur"],157000000)
        fey=next(x for x in d["finance"] if x["club"]=="Feyenoord" and x["metric"]=="net_turnover")
        self.assertEqual([x["season_start"] for x in fey["seasons"]],[2021,2022,2023,2025])
        self.assertEqual(len(d["official_club_season_facts"]),8)
        d["official_club_season_facts"][0]["facts"]["rank"]=1
        with self.assertRaises(ValueError):summarize(d)

    def test_scotland_accounting_series_and_incomplete_hibs(self):
        r=load_registry("SC")
        summarize(r)
        hearts=[x for x in r["finance"] if x["club"]=="Heart of Midlothian"]
        self.assertEqual(len(hearts),2)
        self.assertTrue(all([s["season_start"] for s in f["seasons"]]==list(range(2021,2026)) for f in hearts))
        hibs=[f for f in r["finance"] if f["club"]=="Hibernian" and f["metric"]=="reported_company_turnover"][0]
        self.assertEqual([s["season_start"] for s in hibs["seasons"]],list(range(2021,2025)))
        self.assertEqual(hibs["seasons"][-1]["precision_gbp"],100000)
        self.assertFalse(source_ok("https://cdn.shopify.com/s/files/other/account.pdf",PRIMARY))
        self.assertFalse(source_ok("https://find-and-update.company-information.service.gov.uk/company/OTHER/",PRIMARY))

    def test_heracles_actuals_and_forecasts_separate(self):
        r=load_registry("NL")
        summarize(r)
        accounts={f["metric"]:f for f in r["finance"] if f["club"]=="Heracles"}
        self.assertEqual(len(accounts),2)
        self.assertTrue(all([s["season_start"] for s in f["seasons"]]==list(range(2021,2026)) for f in accounts.values()))
        self.assertEqual(accounts["reported_company_staff_costs"]["seasons"][-1]["amount_eur"],14188350)
        self.assertEqual(accounts["net_turnover"]["seasons"][-1]["amount_eur"],18055829)
        self.assertEqual(build()["totals"]["financial_projection_observations"],6)
        self.assertEqual({(v["season_start"],v["metric"]):v["amount_eur"] for v in r["financial_projections"] if v["club"]=="Heracles"},
                         {(2025,"turnover"):17500000,(2026,"turnover"):13700000,(2026,"reported_costs"):17100000})
        r["financial_projections"][0]["published_date"]="2027-01-01"
        with self.assertRaises(ValueError):summarize(r)

    def test_danish_post_split_is_separate_and_groups_balance(self):
        r=load_registry("DK");out=summarize(r)
        self.assertEqual((out["official_post_split_tables"],out["post_split_rows"]),(11,66))
        totals=build()["totals"]
        self.assertEqual((totals["official_post_split_tables"],totals["post_split_rows"]),(26,150))
        groups={(t["season_start"],t["division"],t["group"]):t for t in r["post_split_tables"]}
        self.assertEqual(groups[(2025,2,"promotion")]["rows"][1]["club"],"AC Horsens")
        self.assertEqual(groups[(2022,1,"survival")]["rows"][0]["club"],"FC Midtjylland")
        self.assertEqual(groups[(2024,1,"championship")]["rows"][0]["club"],"F.C. København")
        groups[(2025,2,"promotion")]["rows"][1]["goals_for"]+=1
        with self.assertRaises(ValueError):summarize(r)

    def test_midtylland_fiscal_period_and_gross_profit(self):
        d=load_registry("DK")
        f={s["metric"]:s for s in d["finance"] if s["club"]=="FC Midtjylland"}
        self.assertEqual(set(f),{"gross_profit","reported_company_staff_costs"})
        self.assertEqual([x["period_months"] for x in f["gross_profit"]["seasons"]],[12,12,13,12,12])
        self.assertEqual(f["gross_profit"]["seasons"][-1]["amount_dkk"],380685000)
        self.assertEqual(f["reported_company_staff_costs"]["seasons"][-1]["amount_dkk"],226539000)
        self.assertTrue(d["financial_projections"][0]["approximate"])
        self.assertEqual(d["financial_projections"][0]["metric"],"profit_before_tax")
        f["gross_profit"]["seasons"][2]["period_months"]=12
        with self.assertRaises(ValueError):summarize(d)


    def test_belgian_swiss_group_stages_no_double_count(self):
        for country,tables,rows in [("BE",9,48),("CH",6,36)]:
            d=load_registry(country); r=summarize(d)
            self.assertEqual((r["official_post_split_tables"],r["post_split_rows"]),(tables,rows))
            self.assertEqual(r["strict_classifications"],0)
            d["post_split_tables"][0]["rows"][0]["points"]+=1
            with self.assertRaises(ValueError): summarize(d)
            d=load_registry(country)
            a,b=d["post_split_tables"][:2]
            a["rows"][0]["club"],b["rows"][0]["club"]=b["rows"][0]["club"],a["rows"][0]["club"]
            with self.assertRaises(ValueError): summarize(d)

    def test_swiss_actual_accounts_and_belgian_unreconciled_turnover(self):
        d=load_registry("CH")
        self.assertEqual(sum(len(x["seasons"]) for x in d["finance"]),150)
        self.assertTrue(all(x["currency"]=="CHF" and x["period_basis"]=="reported_fiscal_year" for x in d["finance"]))
        self.assertEqual(len({x["club"] for x in d["finance"]}),12)
        self.assertNotIn("FC Vaduz",{x["club"] for x in d["finance"]})
        d["finance"][0]["seasons"][0]["amount_eur"]=0
        with self.assertRaises(ValueError): summarize(d)
        d=load_registry("BE")
        rev=next(x for x in d["finance"] if x["metric"]=="reported_turnover_including_transfers")
        self.assertEqual([x["season_start"] for x in rev["seasons"]],[2021,2022,2023,2025])
        self.assertEqual(rev["seasons"][-1]["amount_eur"],117000000)
