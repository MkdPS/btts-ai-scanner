import unittest
from experiments.academy import structural_review_triage as t

YEARS = range(2021, 2026)

def sample(country="DE",club="Hannover 96",division=2,ranks=(11,10,6,9,4),market=(5,11,8,10,6),playoff=()):
    facts=[dict(season_start=y,division=division,final_stage="overall_final",final_rank=r,market_rank=[m,m])
           for y,r,m in zip(YEARS,ranks,market)]
    d2={"seasons":[{**x,"nominal_promotion_zone":"nominal_playoff_rank" if x["season_start"] in playoff else "outside_nominal_promotion_ranks"}
                   for x in facts]}
    return dict(country=country,club=club,division=division,archived_review_facts={"seasons":facts}),d2

class StructuralReviewTriageTests(unittest.TestCase):
    def test_historical_hold_and_policy(self):
        for country,club in t.OLDER_BLOCKERS:
            row,d2=sample(country,club)
            a=t.triage(row,d2,"2026-12-31")
            self.assertEqual(a["status"],"automatic_d2_rule_historical_hold")
            self.assertFalse(a["admission_use"])
            self.assertEqual(t.triage(row,d2,"2026-12-30")["status"],"insufficient_evidence")
        row,d2=sample("DE","Other")
        self.assertEqual(t.triage(row,d2,"2026-12-31")["status"],"older_history_verification_required")

    def test_recent_rule_failure(self):
        row,d2=sample(playoff=(2025,),market=(4,11,8,10,6))
        a=t.triage(row,d2,"2026-12-31")
        self.assertEqual(a["status"],"automatic_d2_rule_recent_condition_failed")
        self.assertEqual(a["nominal_promotion_zone_years"],[2025])
        self.assertEqual(a["market_not_proven_outside_top_four_years"],[2021])
        d2["seasons"][0]["market_rank"]=[5,5]
        self.assertEqual(t.triage(row,d2,"2026-12-31")["status"],"insufficient_evidence")

    def test_d1_exception_not_classification(self):
        row,d2=sample("SA","Al Ittihad",1,(2,1,5,1,5),(4,3,4,4,3))
        a=t.triage(row,None,"2026-12-31")
        self.assertEqual(a["status"],"structural_exception_decision_required")
        self.assertTrue(a["strong_exception_review_candidate"])
        self.assertNotIn("classification",a)
        self.assertFalse(a["admission_use"])
        row["archived_review_facts"]["seasons"].pop()
        self.assertEqual(t.triage(row,None,"2026-12-31")["status"],"insufficient_evidence")
