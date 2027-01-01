import copy
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from experiments.academy.france_reviewed_round import apply, REVIEW, reconcile_rendered_clock
from experiments.academy.france_slate_v3 import card_kickoff, assemble
from experiments.academy.france_standings_crosscheck import LEAGUE, REFERENCE
from experiments.academy.context_v3 import official_context

NOW = datetime.fromisoformat('2026-12-31T21:40:00+00:00')


def inputs():
    review = json.loads(REVIEW.read_text())
    reference = json.loads(REFERENCE.read_text())['rows']
    standings = [dict(t, rank_min=t['rank'], rank_max=t['rank']) for t in reference]
    local = dict(season=review['season'], standings=standings)
    report = dict(status='fresh', france_official_calendar={'status':'unavailable'},
                  current_standings=dict(as_of=NOW.isoformat(), leagues={LEAGUE:local}))
    scan = [dict(match_id='m'+c['official_fixture_id'], status='not_started', date_missing_from_provider=False,
                 kickoff_datetime_utc=card_kickoff(c, review['season'], NOW).isoformat(),
                 research_identity=dict(league_id=LEAGUE, season=review['season'],
                     home_team_id=c['home_team_id'], away_team_id=c['away_team_id'])) for c in review['cards']]
    registry = dict(snapshots=[], fixture_checks=[])
    return report, registry, scan


class ReviewedRoundTests(unittest.TestCase):
    def test_relative_dates_and_utc_clock_reconcile_without_relaxing_admission(self):
        now = datetime.fromisoformat('2027-01-01T11:53:00+00:00')
        review = json.loads(REVIEW.read_text())
        report, registry, scan = inputs()
        local = report['current_standings']['leagues'][LEAGUE]
        report['current_standings']['as_of'] = now.isoformat()
        cards = []
        for ref in review['cards']:
            kick = card_kickoff(ref, review['season'], NOW)
            cards.append(dict(ref, source_url=ref['source_url'].removesuffix('/stats'),
                displayed_day='demain' if kick.day == 2 else ref['displayed_day'],
                displayed_time=f'{kick.hour}H'+(f'{kick.minute:02d}' if kick.minute else '')))
        self.assertIsNone(assemble(review['standings'], cards, local, now, now, scan, registry)[0])
        normalized, evidence = reconcile_rendered_clock(cards, review['season'], now)
        self.assertEqual(evidence['displayed_clock_basis'], 'utc')
        self.assertEqual(evidence['reference_observed_at'], '2026-12-31T21:38:30+00:00')
        snapshot, why = assemble(review['standings'], normalized, local, now, now, scan, registry)
        self.assertEqual(why, 'verified')
        row = dict(scan[2], side='home', method='team_goal', division=1,
                   context_roster_ids=[t['team_id'] for t in snapshot['standings']])
        self.assertTrue(official_context(row, snapshot, now)['stake'])
        # Exercise the actual collector retry path, not just its helper.
        from experiments.academy import france_calendar_v3 as calendar
        report['rows'] = [row]
        with patch.object(calendar, 'parse', side_effect=[ValueError('incomplete_or_duplicate_round'),
                                                        (review['standings'], cards, [])]):
            calendar.enrich(report, now, lambda:'<title>Ligue 1</title>', lambda:'rendered',
                            scan_matches=scan, registry=registry)
        self.assertEqual(report['france_official_calendar']['reviewed_clock_reconciliation'], evidence)
        self.assertTrue(report['france_official_calendar']['admission_use'])
        self.assertEqual(len(registry['snapshots']), 1)
        # Contradictory dates, kickoff, teams, or mixed clocks remain blocked.
        for change in ({'displayed_day':'aujourd’hui'}, {'displayed_time':'17H'},
                       {'home_team_id':'unknown'}, {'displayed_round':'Journée 16'},
                       {'displayed_score':[0,0]}):
            bad = copy.deepcopy(cards)
            bad[0].update(change)
            self.assertIsNone(reconcile_rendered_clock(bad, review['season'], now))
        self.assertIsNone(reconcile_rendered_clock(cards[:-1], review['season'], now))
        self.assertIsNone(reconcile_rendered_clock(cards, review['season'], now+timedelta(days=8)))
        changed = copy.deepcopy(scan)
        changed[0]['kickoff_datetime_utc'] = '2027-01-02T18:00:00Z'
        self.assertIsNone(assemble(review['standings'], normalized, local, now, now, changed, {'snapshots':[]})[0])

    def test_exact_reconciliation_and_stake(self):
        r, registry, scan = inputs()
        self.assertTrue(apply(r, registry, scan, NOW))
        self.assertEqual(len(registry['snapshots'][0]['fixtures']), 9)
        self.assertEqual(registry['snapshots'][0]['source_observed_at'], '2026-12-31T21:38:30+00:00')
        row = dict(scan[2], side='home', method='team_goal', division=1,
                   context_roster_ids=[t['team_id'] for t in registry['snapshots'][0]['standings']])
        self.assertTrue(official_context(row, registry['snapshots'][0], NOW)['stake'])
        self.assertFalse(apply(r, registry, scan, NOW))  # no duplicate context

    def test_stale_review_or_changed_fixture_never_pass(self):
        r, registry, scan = inputs()
        self.assertFalse(apply(r, registry, scan, NOW+timedelta(days=1, minutes=1)))
        for change in ({'status':'finished'}, {'kickoff_datetime_utc':'2027-01-02T19:00:00Z'}):
            c=copy.deepcopy(scan);c[0].update(change)
            self.assertFalse(apply(r, registry, c, NOW))
        self.assertFalse(apply(r, registry, scan+scan[:1], NOW))

    def test_mismatch_or_live_disagreement_never_overridden(self):
        r, registry, scan = inputs()
        r['france_official_calendar']['status']='table_disagrees'
        self.assertFalse(apply(r, registry, scan, NOW))
        r['france_official_calendar']['status']='unavailable'
        r['current_standings']['leagues'][LEAGUE]['standings'][0]['rank_min']=2
        self.assertFalse(apply(r, registry, scan, NOW))
