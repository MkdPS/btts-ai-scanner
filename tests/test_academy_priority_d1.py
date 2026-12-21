import copy
import unittest
from experiments.academy.priority_d1 import load, dossier_summary, fixture_dossier
from experiments.academy.structural_evidence import load_registry, negative_top_evidence
from experiments.academy.coverage_audit import build
from experiments.academy.country_sporting_documentary import load_registry as sporting_registry, summarize

class PriorityD1Tests(unittest.TestCase):
    def test_sporting_candidates_and_negative_evidence_are_separate(self):
        r=dossier_summary()
        self.assertEqual(r["l_2L6d1F"]["sporting_candidates"],{"TOP1":2,"TOP3":2,"unresolved":14})
        self.assertEqual(r["l_4d6Bwl"]["sporting_candidates"],{"TOP3":2,"TOP4":1,"unresolved":9})
        self.assertEqual(sum(l["documentary_non_top12"] for l in r.values()),18)
        reg=load_registry()
        for lid,l in r.items():
            for team,c in l["clubs"].items():
                ident=dict(league_id=lid,away_team_id=team,season="2026/2027")
                negative=negative_top_evidence(ident,reg,"2026-12-21")
                self.assertEqual(bool(negative),c["incompatible_top12_seasons"]>=2)
                self.assertIsNone(c["strict_level"])
                if negative:self.assertNotIn("level",negative)
            self.assertEqual(l["strict_classifications"],0)
            self.assertFalse(l["production_activated"])
        self.assertEqual(r["l_2L6d1F"]["clubs"]["t_3pK6v1"]["sporting_season_counts"]["TOP1"],5)
        self.assertEqual(r["l_4d6Bwl"]["clubs"]["t_1akMDV"]["sporting_season_counts"]["TOP3"],5)
        self.assertEqual(r["l_4d6Bwl"]["clubs"]["t_4O5rx2"]["sporting_candidate"],"TOP4")

    def test_sources_identities_and_historical_phase_fail_closed(self):
        for mutate in [
            lambda d:d["leagues"][0]["clubs"][0]["seasons"].pop(),
            lambda d:d["leagues"][0]["clubs"][0].update(club="Union Saint-Gilloise"),
            lambda d:d["leagues"][0]["clubs"][0]["seasons"][0]["sporting_facts"][0].update(source_url="https://example.com"),
            lambda d:d["leagues"][0]["clubs"][0]["seasons"][2]["rank_record"].update(stage="regular_stage"),
            lambda d:d["leagues"][0]["clubs"][0].update(strict_level="TOP1"),
        ]:
            d=copy.deepcopy(load());mutate(d)
            with self.assertRaises(ValueError):dossier_summary(d)

    def test_method_scoped_dossiers_never_authorize_admission(self):
        ident=dict(league_id="l_4d6Bwl",season="2026/2027",home_team_id="t_1akMDV",away_team_id="t_4BMKXx")
        for method in ("ldem","team_goal"):
            row=fixture_dossier(ident,"2026-12-21",method)
            self.assertEqual(row["method"],method)
            self.assertFalse(row["admission_authorized"])
            self.assertEqual(row["strict_integration_status"],"not_certified")
            self.assertIsNone(fixture_dossier(ident,"2026-12-20",method))
            self.assertIsNone(fixture_dossier(dict(ident,away_team_id="unknown"),"2026-12-21",method))
        self.assertEqual(build()["totals"]["strict_integrated_leagues"],0)

    def test_union_accounts_actuals_and_comparative_conflict(self):
        d=sporting_registry("BE")
        records={f["metric"]:f for f in d["finance"] if f["club"]=="Union Saint-Gilloise"}
        self.assertEqual(len(records),5)
        self.assertEqual([x["amount_eur"] for x in records["reported_company_staff_costs"]["seasons"]],[15940461,22402457,23053895,23185420])
        self.assertEqual([x["season_start"] for x in records["reported_cost_of_sales_and_services"]["seasons"]],[2021,2023,2024])

    def test_accounting_coverage_is_not_comparable_budget_coverage(self):
        r=dossier_summary()
        union=r["l_2L6d1F"]["clubs"]["t_3pK6v1"]
        self.assertEqual(union["finance_sporting_periods"],5)
        check=union["documentary_checklist"]
        self.assertFalse(any(f["five_periods_documented"] for f in check["actual_finance_series"]))
        self.assertFalse(check["independently_reviewed_financial_comparability"])
        self.assertIsNone(union["strict_level"])
        lugano=r["l_4d6Bwl"]["clubs"]["t_1akMDV"]
        self.assertEqual(lugano["finance_sporting_periods"],0)
        self.assertEqual(lugano["finance_fiscal_periods"],5)
        self.assertEqual(lugano["documentary_checklist"]["budget_projection_seasons"],[2025])
        self.assertTrue(all(f["period_basis"]=="reported_fiscal_year"
                            for f in lugano["documentary_checklist"]["actual_finance_series"]))
        projection=sporting_registry("CH")["financial_projections"][0]
        self.assertEqual(projection["amount_chf"],30000000)
        self.assertEqual(projection["kind"],"budget")

    def test_season_goals_are_not_retroactively_inferred(self):
        r=dossier_summary()
        lugano=r["l_4d6Bwl"]["clubs"]["t_1akMDV"]["documentary_checklist"]
        self.assertEqual(lugano["dated_historical_season_goals"],{
            2023:["league_top_three"],2024:["league_top_three"],
            2025:["league_europe_ticket","league_top_six_and_uefa_league_phase"]})
        self.assertEqual(lugano["missing_explicit_season_goal_years"],[2021,2022])
        self.assertEqual(lugano["current_season_goals"],["league_top_six_and_uefa_league_phase"])
        brugge=r["l_2L6d1F"]["clubs"]["t_1mTmMO"]["documentary_checklist"]
        self.assertEqual(brugge["dated_historical_season_goals"],{})
        self.assertFalse(lugano["independently_reviewed_ambition_compatibility"])

    def test_attributed_sources_and_budget_validation_fail_closed(self):
        for mutation in [
            lambda d:d["financial_projections"][0].update(source_url="https://example.com"),
            lambda d:d["financial_projections"][0].update(currency="EUR"),
            lambda d:d["financial_projections"][0].update(published_date="2027-01-01"),
            lambda d:d["ambition"][-1].update(published_date="2027-01-01"),
            lambda d:d["ambition"][-1].update(statement_type="relayed_media_statement"),
            lambda d:d["ambition"][-1].update(goal_code="unspecified"),
        ]:
            d=sporting_registry("CH")
            mutation(d)
            with self.assertRaises((ValueError, KeyError)):summarize(d)
