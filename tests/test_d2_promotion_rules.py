import json
import tempfile
import unittest
from pathlib import Path
from experiments.academy import d2_promotion_rules as rules
from experiments.academy.structural_dossiers_v3 import ROOT, dossier, load
from experiments.academy.structural_coverage_v3 import d2_review_evidence


class PromotionRulesTests(unittest.TestCase):
    def test_exact_season_scoped_formats(self):
        r=rules.load(ROOT,"2026-12-30")
        self.assertEqual(len(r),30)
        self.assertEqual(r["EN",2025]["playoff_ranks"],[3,4,5,6])
        self.assertEqual(r["EN",2026]["playoff_ranks"],[3,4,5,6,7,8])
        self.assertEqual(r["FR",2022]["playoff_ranks"],[])
        self.assertEqual(r["FR",2021]["d1_opponent_rank"],18)
        self.assertEqual(r["FR",2023]["d1_opponent_rank"],16)
        self.assertEqual(r["DE",2025]["playoff_ranks"],[3])
        self.assertTrue(r["ES",2026]["reserve_promotion_prohibited"])
        self.assertIsNone(r["ES",2025]["reserve_promotion_prohibited"])
        self.assertFalse(r["IT",2026]["individual_eligibility_verified"])
        self.assertNotIn(("EN",2027),r)
        self.assertEqual(rules.load(ROOT,"2026-12-29"),{})

    def test_conditional_and_nominal_not_actual_qualification(self):
        r=rules.load(ROOT,"2026-12-30")
        self.assertEqual(rules.nominal_zone(r["IT",2025],3),"conditional_promotion_rank_gap_unverified")
        self.assertEqual(rules.nominal_zone(r["FR",2022],3),"outside_nominal_promotion_ranks")
        self.assertEqual(rules.nominal_zone(r["EN",2025],7),"outside_nominal_promotion_ranks")
        self.assertEqual(rules.nominal_zone(r["EN",2026],7),"nominal_playoff_rank")
        self.assertIsNone(rules.nominal_zone(r["EN",2026],True))

    def test_conflict_and_untrusted_source_fail_closed(self):
        a=json.loads((ROOT/rules.ARCHIVE).read_text())
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/rules.ARCHIVE;p.parent.mkdir()
            for mutation in ("duplicate", "bad_source"):
                b=json.loads(json.dumps(a))
                if mutation=="duplicate":b["rows"].append(b["rows"][0])
                else:b["rows"][0]["source_urls"]=["https://example.com"]
                p.write_text(json.dumps(b))
                self.assertEqual(rules.load(tmp,"2026-12-30"),{})

    def test_documentary_evidence_no_tier_conversion(self):
        ds=load();r=rules.load(ROOT,"2026-12-30")
        d=dossier("ES",2,"Eibar","2026/2027","2026-12-30",ds)
        evidence=d2_review_evidence(d,r)
        self.assertEqual(evidence["historical_rules_documented_years"],list(range(2021,2026)))
        self.assertEqual(evidence["seasons"][0]["nominal_promotion_zone"],"nominal_playoff_rank")
        self.assertFalse(evidence["strict_classification"])
        self.assertTrue(evidence["current_profile_and_eligibility_review_required"])
        self.assertFalse(d["certified"])
        d=dossier("EN",2,"Watford","2026/2027","2026-12-30",ds)
        evidence=d2_review_evidence(d,r)
        self.assertIsNone(evidence["seasons"][0]["promotion_rule"])
        self.assertEqual(evidence["current_promotion_rule"]["season_start"],2026)
        self.assertFalse(evidence["strict_classification"])
