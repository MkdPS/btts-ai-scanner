import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory

ROOT=market.ROOT

class BrazilMarketEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'docs/brazil-transfermarkt-season-totals-2026-12-30.json').read_text())
        self.history=json.loads((ROOT/'experiments/academy/brazil_d1_sporting_history.json').read_text())

    def test_five_official_rosters_and_tied_values(self):
        tables=market.compare(self.data,self.history)
        self.assertEqual([t['season_start'] for t in tables],list(range(2022,2027)))
        self.assertEqual([t['market_clubs'] for t in tables],[20]*5)
        for t in tables:
            self.assertTrue(t['historical_roster_matches_archive'])
            self.assertIsNone(t['effective_date'])
            self.assertFalse(t['dated_relative_certified'])
        self.assertEqual([r['rank_min'] for r in market.for_club(tables,'BR',1,['Flamengo'],range(2022,2027),'2026-12-30')],[1,1,1,1,2])
        tied=[(r['rank_min'],r['rank_max']) for r in tables[2]['rows'] if r['club'] in {'Criciúma','Vitória'}]
        self.assertEqual(tied,[(17,18),(17,18)])

    def test_wrong_display_selector_and_invalid_archive_rejected(self):
        for field,value in [('displayed_season',2021),('source_url',self.data['observations'][1]['source_url'])]:
            altered=copy.deepcopy(self.data)
            altered['observations'][0][field]=value
            with self.assertRaises(ValueError):
                market.compare(altered,self.history)
        self.history['seasons'][0]['rows'].pop()
        with self.assertRaises(ValueError):
            market.compare(self.data,self.history)

    def test_roster_enrichment_with_promotion_gaps(self):
        scope={'rows':[dict(country='BR',division=1,status='provider_candidate_with_matches')]}
        result=inventory.summarize(ROOT,scope,[],'2026-12-30')
        self.assertEqual(result['clubs_with_five_comparable_market_seasons'],7)
        clubs=result['leagues'][0]['clubs']
        self.assertEqual(next(c for c in clubs if c['source_name']=='Santos FC - SP')['missing_comparable_market_years'],[2024])
        self.assertEqual(next(c for c in clubs if c['source_name']=='Vila Nova - GO')['comparable_market_years'],[])
        for club in clubs:
            self.assertIsNone(club['classification'])
            self.assertIsNone(club['provider_binding'])
            self.assertFalse(club['match_admission'])
