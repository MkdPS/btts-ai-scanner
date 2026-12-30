import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory

ROOT=market.ROOT

class ArgentinaMarketEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'docs/argentina-transfermarkt-season-totals-2026-12-30.json').read_text())
        self.history=json.loads((ROOT/'experiments/academy/argentina_d1_sporting_history.json').read_text())

    def test_five_yearly_rosters_and_phase_provenance(self):
        tables=market.compare(self.data,self.history)
        self.assertEqual([t['season_start'] for t in tables],list(range(2022,2027)))
        self.assertEqual([t['market_clubs'] for t in tables],[28,28,28,30,30])
        self.assertEqual([t['source_phase'] for t in tables],['liga_profesional']*3+['apertura']*2)
        for t in tables:
            self.assertTrue(t['historical_roster_matches_archive'])
            self.assertIsNone(t['effective_date'])
            self.assertFalse(t['dated_relative_certified'])
        self.assertEqual([r['rank_min'] for r in market.for_club(tables,'AR',1,['River Plate'],range(2022,2027),'2026-12-30')],[2,1,1,1,2])

    def test_cross_phase_selector_and_archive_rejected(self):
        for field,value in [('displayed_season',2024),('source_phase','clausura'),
                            ('competition_code','AR1N'),('source_url',self.data['observations'][0]['source_url'])]:
            altered=copy.deepcopy(self.data)
            altered['observations'][3][field]=value
            with self.assertRaises(ValueError):
                market.compare(altered,self.history)
        self.history['seasons'][3]['stage']='regular_season'
        with self.assertRaises(ValueError):
            market.compare(self.data,self.history)

    def test_roster_enrichment_with_promotion_gaps(self):
        scope={'rows':[dict(country='AR',division=1,status='provider_candidate_with_matches')]}
        result=inventory.summarize(ROOT,scope,[],'2026-12-30')
        self.assertEqual(result['clubs_with_five_comparable_market_seasons'],23)
        clubs=result['leagues'][0]['clubs']
        self.assertEqual(next(c for c in clubs if c['source_name']=='Godoy Cruz')['missing_comparable_market_years'],[2026])
        self.assertEqual(next(c for c in clubs if c['source_name']=='Deportivo Madryn')['comparable_market_years'],[])
        for club in clubs:
            self.assertIsNone(club['classification'])
            self.assertIsNone(club['provider_binding'])
            self.assertFalse(club['match_admission'])
