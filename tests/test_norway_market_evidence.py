import copy
import json
import unittest
from experiments.academy import season_market_evidence as market
from experiments.academy import external_roster_inventory as inventory

ROOT=market.ROOT

class NorwayMarketEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'docs/norway-transfermarkt-season-totals-2026-12-30.json').read_text())
        self.history=json.loads((ROOT/'experiments/academy/norway_d1_sporting_history.json').read_text())

    def test_calendar_season_comparison_matches_all_five_official_rosters(self):
        tables=market.compare(self.data,self.history)
        self.assertEqual([t['season_start'] for t in tables],list(range(2022,2027)))
        self.assertEqual(sum(t['market_clubs'] for t in tables),80)
        for t in tables:
            self.assertTrue(t['historical_roster_matches_archive'])
            self.assertIsNone(t['effective_date'])
            self.assertFalse(t['dated_relative_certified'])
        self.assertEqual([r['rank_min'] for r in market.for_club(tables,'NO',1,['Bodø/Glimt'],range(2022,2027),'2026-12-30')],[1]*5)

    def test_wrong_display_or_selector_rejected(self):
        for field,value in [('displayed_season',2021),('source_url',self.data['observations'][1]['source_url'])]:
            altered=copy.deepcopy(self.data)
            altered['observations'][0][field]=value
            with self.assertRaises(ValueError):
                market.compare(altered,self.history)

    def test_missing_roster_member_cannot_rank(self):
        self.data['observations'][0]['rows'].pop()
        first=market.compare(self.data,self.history)[0]
        self.assertFalse(first['historical_roster_matches_archive'])
        self.assertTrue(all(r['rank_min'] is None for r in first['rows']))

    def test_documentary_roster_enrichment_does_not_activate(self):
        scope={'rows':[dict(country=c,division=1,status='provider_candidate_with_matches') for c in inventory.CONTRACTS]}
        result=inventory.summarize(ROOT,scope,[],'2026-12-30')
        no=next(l for l in result['leagues'] if l['country']=='NO')
        self.assertEqual(no['clubs_with_five_comparable_market_seasons'],8)
        self.assertEqual(result['clubs_with_five_comparable_market_seasons'],sum(l['clubs_with_five_comparable_market_seasons'] for l in result['leagues']))
        for club in no['clubs']:
            self.assertIsNone(club['classification'])
            self.assertIsNone(club['provider_binding'])
            self.assertFalse(club['match_admission'])
        promoted=next(c for c in no['clubs'] if c['source_name']=='Lillestrøm')
        self.assertEqual(promoted['missing_comparable_market_years'],[2025])
