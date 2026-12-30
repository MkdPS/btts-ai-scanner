import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory

ROOT=market.ROOT

class JapanMarketEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'docs/japan-transfermarkt-season-totals-2026-12-30.json').read_text())
        self.history=json.loads((ROOT/'experiments/academy/japan_d1_sporting_history.json').read_text())

    def test_five_official_memberships_and_tied_values(self):
        tables=market.compare(self.data,self.history)
        self.assertEqual([t['season_start'] for t in tables],list(range(2021,2026)))
        self.assertEqual([t['market_clubs'] for t in tables],[20,18,18,20,20])
        for t in tables:
            self.assertTrue(t['historical_roster_matches_archive'])
            self.assertIsNone(t['effective_date'])
            self.assertFalse(t['dated_relative_certified'])
        names={'Tokyo Verdy','Shonan Bellmare'}
        tied=[(r['rank_min'],r['rank_max']) for r in tables[3]['rows'] if r['club'] in names]
        self.assertEqual(tied,[(17,18),(17,18)])

    def test_wrong_display_selector_and_transition_rejected(self):
        for field,value in [('displayed_season',2020),('source_url',self.data['observations'][1]['source_url'])]:
            altered=copy.deepcopy(self.data)
            altered['observations'][0][field]=value
            with self.assertRaises(ValueError):
                market.compare(altered,self.history)
        altered=copy.deepcopy(self.data)
        b=altered['observations'][0]
        b.update(season_start=2026,displayed_season=2026,
            source_url='https://www.transfermarkt.de/j1-league/startseite/wettbewerb/JAP1/saison_id/2025')
        with self.assertRaises(ValueError):
            market.compare(altered,self.history)

    def test_newly_promoted_and_full_histories_remain_documentary(self):
        scope={'rows':[dict(country='JP',division=1,status='provider_candidate_with_matches')]}
        result=inventory.summarize(ROOT,scope,[],'2026-12-30')
        self.assertEqual(result['clubs_with_five_comparable_market_seasons'],12)
        clubs=result['leagues'][0]['clubs']
        self.assertEqual(next(c for c in clubs if c['source_name']=='JEF United Chiba')['comparable_market_years'],[])
        self.assertEqual(next(c for c in clubs if c['source_name']=='Kyoto Sanga F.C.')['missing_comparable_market_years'],[2021])
        for club in clubs:
            self.assertIsNone(club['classification'])
            self.assertIsNone(club['provider_binding'])
            self.assertFalse(club['match_admission'])
