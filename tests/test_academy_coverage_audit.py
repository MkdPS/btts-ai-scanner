import unittest
from experiments.academy.coverage_audit import build
from experiments.academy.country_sporting_documentary import load_registry, summarize, source_ok, PRIMARY


class CoverageAuditTests(unittest.TestCase):
    def test_inventory_and_sources(self):
        r=build()
        t=r["totals"]
        self.assertEqual((t["countries"],t["leagues"],t["table_count"],t["club_seasons"]),(28,41,210,3468))
        self.assertEqual(t["divisions"],{"1":28,"2":13})
        self.assertEqual(t["official_full_tables"],64)
        self.assertEqual(t["secondary_rank_points_corroborated"],15)
        self.assertEqual(t["secondary_without_full_official_rank_points"],131)
        self.assertTrue(all(l["seasons"]==5 for l in r["leagues"]))
        self.assertTrue(all(not l["production_activated_by_documentary_register"] for l in r["leagues"]))

    def test_technical_scope_is_not_activation(self):
        r=build()
        self.assertEqual(r["totals"]["technical_scope"],{"mapped_d1_review_queue":5,
                         "mapped_d2_review_queue":5,"d2_not_mapped":8,
                         "requires_official_d1_verification":23})
        self.assertTrue(all(l["documentary_strict_classifications"]==0 for l in r["leagues"]))

    def test_provider_intake_excludes_turkish_second_division(self):
        r=build()
        self.assertEqual(r["provider_intake"]["counts"],{
            "catalogue_candidates":33,"candidates_with_matches":31,
            "candidates_flagged_complete_events":28,
            "not_identified_in_cache":8})
        self.assertFalse(any(l["country"]=="TR" and l["division"]==2 for l in r["leagues"]))
        self.assertTrue(any(l["country"]=="TR" and l["division"]==1 for l in r["leagues"]))
        self.assertIn({"country":"TR","division":2,"reason":"user scope; historical rows retained"},r["excluded_from_scope"])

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
