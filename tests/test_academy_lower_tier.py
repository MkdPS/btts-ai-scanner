import unittest
from pathlib import Path
from experiments.academy.lower_tier import promotion_proxy,expected_size,stake_proxy,SCHEMA
from experiments.team_goal_a.backtest import Match
from app.academy_report import lower_tier_report

class LowerTierAuditTest(unittest.TestCase):
    def test_completed_five_seasons_exact_history_and_ties(self):
        d='en.2';schedules={};tables={}
        for y in range(2019,2024):
            end=f'{y+1}-05-01'
            for div in ('en.1','en.2'):
                schedules[div,y]=[Match(end,'X','Y',(0,0),None)]
            tables['en.1',y]={'strong':10}
            tables['en.2',y]={'lower':1,**{f'c{i}':10-i for i in range(7)}}
        self.assertEqual(promotion_proxy('strong',d,2024,'2024-08-01',schedules,tables),'promotion_proxy')
        self.assertEqual(promotion_proxy('lower',d,2024,'2024-08-01',schedules,tables),'lower_proxy')
        self.assertIsNone(promotion_proxy('unknown',d,2024,'2024-08-01',schedules,tables))
        self.assertIsNone(promotion_proxy('strong','fr.2',2024,'2024-08-01',schedules,tables))
        # Ties spanning the cutoff are missing evidence, not guessed ranks.
        tables['en.2',2023]['lower']=5
        self.assertIsNone(promotion_proxy('lower',d,2024,'2024-08-01',schedules,tables))
        schedules['en.2',2023]=[Match('2024-08-01','X','Y',(0,0),None)]
        self.assertIsNone(promotion_proxy('strong',d,2024,'2024-08-01',schedules,tables))

    def test_coverage_and_no_strict_conversion(self):
        r=lower_tier_report();self.assertEqual(r['schema'],SCHEMA)
        self.assertEqual(r['production_selections'],0);self.assertEqual(r['strict_selections'],0)
        self.assertEqual(sum(w['matches'] for w in r['windows'] if w['status']=='audited'),r['ldem']['all_matches']['n'])
        self.assertEqual(sum(x['ldem']['all_matches']['n'] for x in r['by_league'].values()),r['ldem']['all_matches']['n'])
        self.assertEqual(r['ldem']['factual']['n'],r['ldem']['factual']['won']+r['ldem']['factual']['lost'])
        self.assertLessEqual(r['ldem']['factual_plus_proxy_stake']['n'],r['ldem']['factual_plus_promotion_proxy']['n'])
        for d in ('es.2','it.2','fr.2'):
            self.assertEqual(r['by_league'][d]['ldem']['factual_plus_promotion_proxy']['n'],0)
        self.assertEqual(expected_size('it.2',2018),19)
        self.assertEqual(expected_size('fr.2',2024),18)

    def test_stake_proxy_only_after_half_and_within_three_points(self):
        pts={str(i):50-i*5 for i in range(18)};played={t:17 for t in pts}
        self.assertTrue(stake_proxy(pts,played,'1',18,3))
        self.assertFalse(stake_proxy(pts,played,'9',18,3))
        played['1']=10;self.assertFalse(stake_proxy(pts,played,'1',18,3))
