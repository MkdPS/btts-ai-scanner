import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory

ROOT=market.ROOT

class CyprusMarketEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'docs/cyprus-transfermarkt-season-totals-2026-12-30.json').read_text())
        self.history=json.loads((ROOT/'experiments/academy/cyprus_d1_sporting_history.json').read_text())

    def test_five_regular_stage_memberships(self):
        tables=market.compare(self.data,self.history)
        self.assertEqual([t['season_start'] for t in tables],list(range(2021,2026)))
        self.assertEqual([t['market_clubs'] for t in tables],[12,14,14,14,14])
        for t in tables:
            self.assertTrue(t['historical_roster_matches_archive'])
            self.assertIsNone(t['effective_date'])
            self.assertFalse(t['dated_relative_certified'])
        self.assertEqual([r['rank_min'] for r in market.for_club(tables,'CY',1,['Pafos FC'],range(2021,2026),'2026-12-30')],[4,1,1,1,1])

    def test_wrong_selector_invalid_archive_and_missing_club(self):
        altered=copy.deepcopy(self.data)
        altered['observations'][0]['source_url']=self.data['observations'][1]['source_url']
        with self.assertRaises(ValueError):
            market.compare(altered,self.history)
        altered=copy.deepcopy(self.history)
        altered['seasons'][0]['stage']='championship_group'
        with self.assertRaises(ValueError):
            market.compare(self.data,altered)
        self.data['observations'][0]['rows'].pop()
        r=market.compare(self.data,self.history)[0]
        self.assertFalse(r['historical_roster_matches_archive'])
        self.assertTrue(all(x['rank_min'] is None for x in r['rows']))

    def test_current_roster_documentary_no_admission(self):
        scope={'rows':[dict(country='CY',division=1,status='provider_candidate_with_matches')]}
        result=inventory.summarize(ROOT,scope,[],'2026-12-30')
        self.assertEqual(result['clubs_with_five_comparable_market_seasons'],8)
        clubs=result['leagues'][0]['clubs']
        self.assertEqual(next(c for c in clubs if c['source_name']=='Krasava ΕΝΥ')['comparable_market_years'],[2025])
        for club in clubs:
            self.assertIsNone(club['classification'])
            self.assertIsNone(club['provider_binding'])
            self.assertFalse(club['match_admission'])
