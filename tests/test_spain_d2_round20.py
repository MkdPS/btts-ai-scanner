import json
import unittest
from copy import deepcopy
from collections import Counter
from datetime import datetime, timedelta

from experiments.academy.current_standings import build
from experiments.academy.context_v3 import verified_fixture, verified_rule_source
from experiments.academy.reviewed_league_calendar import ES2, apply
from experiments.academy.standings_repair import (
    ES2_LEAGUE, ES2_RESULTS, ES2_VERIFIED_AT, SEASON, reconcile,
)

NOW = datetime.fromisoformat('2027-01-01T20:49:00+00:00')
DAY, HOME, HOME_NAME, AWAY, AWAY_NAME, GF, GA = ES2_RESULTS[0]


class SpainD2Round20Tests(unittest.TestCase):
    def test_exact_result_is_standings_only_and_idempotent(self):
        teams = {HOME: {'team_name': HOME_NAME}, AWAY: {'team_name': AWAY_NAME}}
        args = (ES2_LEAGUE, SEASON, teams)
        games = []
        extra, proof = reconcile(*args, games, NOW, '2026-12-31')
        self.assertEqual(games, [])
        self.assertEqual(extra, [dict(date=DAY, home_team_id=HOME, away_team_id=AWAY,
                                      score_home=2, score_away=2)])
        self.assertNotIn('id', extra[0])
        self.assertNotIn('issue', proof)
        self.assertEqual(proof['scope'], 'standings_only')
        self.assertEqual(proof['supplemented_matches'], 1)
        again, proof = reconcile(*args, extra, NOW, '2026-12-31')
        self.assertEqual(again, [])
        self.assertEqual(proof['provider_confirmed_matches'], 1)
        self.assertEqual(reconcile(ES2_LEAGUE, '2027/2028', teams, [], NOW, '2026-12-31'), ([], None))
        for bad in (dict(extra[0], score_home=3), dict(extra[0], date='2026-11-03'),
                    dict(extra[0], away_team_id='different'), *[extra * 2]):
            with self.assertRaises(ValueError):
                reconcile(*args, bad if isinstance(bad, list) else [bad], NOW, '2026-12-31')
        with self.assertRaises(ValueError):
            reconcile(*args, [], ES2_VERIFIED_AT-timedelta(seconds=1), '2026-12-31')
        with self.assertRaises(ValueError):
            reconcile(ES2_LEAGUE, SEASON, {**teams, HOME: {'team_name':'Other'}}, [], NOW, '2026-12-31')

    def test_reconstructed_table_updates_points_not_archive(self):
        # Synthetic small sample for mechanistic regression, not league evidence.
        names = {HOME: HOME_NAME, AWAY: AWAY_NAME, 'a':'A', 'b':'B', 'c':'C', 'd':'D'}
        games = [dict(id=str(n), league_id=ES2_LEAGUE, season=SEASON, country='ESP',
                      source_catalogue='PitchAPI /leagues', status='finished', date='2026-12-21',
                      home_team_id=h, away_team_id=a, score_home=0, score_away=0)
                 for n,(h,a) in enumerate(((HOME,'a'),(AWAY,'b'),('c','d')))]
        before = deepcopy(games)
        scope = {'rows': [{'provider_id': ES2_LEAGUE,'status':'provider_candidate_with_matches','division':2}]}
        counts = Counter(t for g in games for t in (g['home_team_id'],g['away_team_id']))
        cache = {'generated_at': NOW.isoformat(), 'leagues': {ES2_LEAGUE: dict(
            league_id=ES2_LEAGUE, season=SEASON, teams_count=6, matches_processed=3,
            league_name='LaLiga2', teams={t:dict(team_name=n,matches=counts[t]) for t,n in names.items()})}}
        report = build(games, cache, scope, NOW)
        self.assertFalse(report['official'])
        league = report['leagues'][ES2_LEAGUE]
        self.assertEqual((league['provider_matches'], league['matches']), (3,4))
        rows = {r['team_id']:r for r in league['standings']}
        for t in (HOME,AWAY):
            self.assertEqual(tuple(rows[t][k] for k in ('played','points','goals_for','goals_against')), (2,2,2,2))
        self.assertEqual(games, before)

    def inputs(self):
        d = json.loads(ES2.read_text())
        scan = [dict(match_id=f['match_id'], research_identity=f['research_identity'],
                     kickoff_datetime_utc=f['kickoff_datetime_utc'], status='not_started',
                     date_missing_from_provider=False, division=2) for f in d['fixtures']]
        return dict(status='fresh',rows=[dict(v,missing=['league_fixture_verification']) for v in scan]), {'fixture_checks':[]}, scan

    def test_all_eleven_fixtures_verified_without_stake(self):
        r, registry, scan = self.inputs()
        apply(r, registry, scan, NOW)
        self.assertEqual(r['spain_d2_reviewed_calendar']['counts'], {'fixture_verified':11})
        self.assertEqual(len(registry['fixture_checks']), 11)
        for row, check in zip(scan,registry['fixture_checks']):
            self.assertTrue(verified_fixture(row,check,NOW))
        self.assertFalse(verified_rule_source(dict(league_id=ES2_LEAGUE,season=SEASON,division=2,
                            rules_source='https://www.laliga.com/laliga-hypermotion/clasificacion'),NOW))
        apply(r, registry, scan, NOW)
        self.assertEqual(len(registry['fixture_checks']), 11)

    def test_mismatch_and_duplicate_hold_and_expiration(self):
        r, registry, scan = self.inputs()
        scan[1]['kickoff_datetime_utc'] = '2027-01-02T15:00:00Z'
        apply(r, registry, scan+scan[:1], NOW)
        self.assertEqual(r['spain_d2_reviewed_calendar']['counts'],
                         {'identity_unconfirmed':1,'kickoff_disagreement':1,'fixture_verified':9})
        self.assertEqual(r['rows'][1]['fixture_hold']['status'], 'official_kickoff_disagreement')
        self.assertEqual(len(registry['fixture_checks']),9)
        for when in (NOW-timedelta(hours=1), NOW+timedelta(days=8)):
            r, registry, scan = self.inputs()
            apply(r, registry, scan, when)
            self.assertEqual(registry['fixture_checks'], [])
            self.assertNotIn('spain_d2_reviewed_calendar',r)
