import copy
import json
from pathlib import Path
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
        self.assertEqual(s['clubs_with_partial_finance'],7)
        self.assertEqual(s['clubs_with_partial_ambition'],7)
        self.assertEqual(s['production_selections'],0)

    def test_secondary_crosschecks_do_not_create_structural_classes(self):
        expected = {
            'Bolton Wanderers': [(3,9,73),(3,5,81),(3,3,87),(3,8,68),(3,5,75)],
            'Burnley': [(1,18,35),(2,1,101),(1,19,24),(2,2,100),(1,19,22)],
            'Cardiff City': [(2,18,53),(2,21,49),(2,12,62),(2,24,44),(3,2,91)],
            'Millwall': [(2,9,69),(2,8,68),(2,13,59),(2,8,66),(2,3,83)],
            'Swansea City': [(2,15,61),(2,10,66),(2,14,57),(2,11,61),(2,11,64)],
            'Wolverhampton Wanderers': [(1,10,51),(1,13,41),(1,14,46),(1,16,42),(1,20,20)],
        }
        seen = set()
        for c in self.inventory['clubs']:
            if c['name'] not in expected:
                continue
            seen.add(c['name'])
            self.assertIsNone(c['structural_level'])
            self.assertEqual([(r['division'],r['rank'],r['points']) for r in c['seasons']], expected[c['name']])
            for r in c['seasons']:
                self.assertEqual(r['corroborating_source_type'],'historical_secondary')
                self.assertTrue(r['corroborating_source_url'].startswith('https://www.transfermarkt.com/'))
                self.assertNotEqual(r['corroborating_source_url'], r['source_url'])
                self.assertLessEqual(r['corroboration_checked_date'], self.inventory['review_date'])
        self.assertEqual(seen,set(expected))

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


class D1DocumentaryNotesTests(unittest.TestCase):
    def test_partial_notes_are_not_reviews(self):
        path=Path(__file__).resolve().parents[1]/'experiments'/'academy'/'prospective_documentary_notes_2026-12-21.json'
        data=json.loads(path.read_text())
        self.assertEqual(data['mode'],'documentary_only')
        self.assertEqual(data['strict_reviews_added'],0)
        self.assertEqual(data['production_selections'],0)
        self.assertEqual(len(data['dossiers']),6)
        for row in data['dossiers']:
            self.assertEqual(row['eligibility'],'not_validated')
            self.assertNotIn('outcome',row)
            self.assertTrue(row['gaps'])
            for key in row['review_keys']:
                match,method,side=json.loads(key)
                self.assertEqual(match,row['match_id'])
                self.assertEqual(method,'team_goal')
                self.assertIn(side,('home','away'))
            if 'ldem_review_id' in row:
                self.assertEqual(row['ldem_review_id'],row['match_id'])
            for source in row['sources']:
                self.assertTrue(source['url'].startswith('https://'))
                if source['published_on'] is not None:
                    self.assertLessEqual(source['published_on'],data['date'])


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
