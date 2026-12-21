import copy
import unittest
from experiments.academy.d2_documentary import load_registry, summarize
from experiments.academy.readiness import cohort, build


class DocumentaryInventoryTests(unittest.TestCase):
    def setUp(self):
        self.inventory=load_registry()['inventory']

    def test_inventory(self):
        s=summarize(self.inventory)
        self.assertEqual((s['clubs'],s['season_records'],s['ranks_documented']),(38,190,189))
        self.assertEqual(s['dossiers'],{'team_goal':29,'ldem':4})
        self.assertEqual(s['fixture_count'],19)
        self.assertEqual(s['calendar_status'],{'official_dated':7,'official_dynamic':11,'official_date_only':1})
        self.assertEqual(s['strict_reviews'],0)
        self.assertEqual(s['clubs_with_partial_finance'],5)
        self.assertEqual(s['clubs_with_partial_ambition'],4)
        self.assertEqual(s['production_selections'],0)

    def test_no_inferred_class_or_strict_review(self):
        a=copy.deepcopy(self.inventory);a['clubs'][0]['structural_level']='TOP1'
        with self.assertRaises(ValueError):summarize(a)
        a=copy.deepcopy(self.inventory);a['fixtures'][0]['strict_review']=True
        with self.assertRaises(ValueError):summarize(a)

    def test_no_duplicate_or_future_evidence(self):
        a=copy.deepcopy(self.inventory);a['clubs'].append(a['clubs'][0])
        with self.assertRaises(ValueError):summarize(a)
        a=copy.deepcopy(self.inventory);a['fixtures'][0]['calendar']['published_date']='2026-12-30'
        with self.assertRaises(ValueError):summarize(a)

    def test_no_bad_identity_or_checklist(self):
        a=copy.deepcopy(self.inventory);a['fixtures'][0]['home_team']='Other'
        with self.assertRaises(ValueError):summarize(a)
        a=copy.deepcopy(self.inventory);a['fixtures'][0]['checklist']['evidence']['away_last_match'][-2:]=[4,0]
        with self.assertRaises(ValueError):summarize(a)


class ReadinessTests(unittest.TestCase):
    def test_no_outcome_vs_unknown(self):
        s={'selected':0,'won':0,'lost':0,'pending':2,'total':2}
        self.assertEqual(cohort('ok',s)['status'],'no_outcomes')
        self.assertIsNone(cohort('ok',s)['rate_pct'])
        self.assertIsNone(cohort('stale',s)['resolved'])
        self.assertIsNone(cohort('ok',dict(s,won=1))['resolved'])

    def test_interval_and_sample_milestones(self):
        s={'selected':100,'won':75,'lost':25,'pending':1,'total':101}
        r=cohort('ok',s)
        self.assertEqual(r['status'],'preliminary')
        self.assertEqual(r['rate_pct'],75)
        self.assertEqual(r['wilson_95'],[65.7,82.45])
        self.assertEqual(r['remaining_to_review'],200)

    def test_old_top_not_merged(self):
        s={'selected':1,'won':1,'lost':0,'pending':0,'total':1}
        result=build({'status':'ok','report':{'strict':s}},{'status':'ok','report':{'methods':{'ldem':{'strict':s},'team_goal':{'strict':s}}}})
        self.assertIsNone(result['cohorts']['team_goal_d1']['resolved'])
        self.assertFalse(result['profitability_validated'])


if __name__=='__main__':unittest.main()
