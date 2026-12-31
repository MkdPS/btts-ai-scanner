import copy
import json
import unittest
from datetime import datetime, timedelta
from experiments.academy.france_reviewed_round import apply, REVIEW
from experiments.academy.france_slate_v3 import card_kickoff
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
