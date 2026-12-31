import copy
import json
import unittest
from datetime import datetime, timedelta
from experiments.academy.reviewed_league_calendar import apply, UAE
from experiments.academy.context_v3 import verified_fixture

NOW=datetime.fromisoformat('2026-12-31T21:44:00+00:00')


def inputs():
    d=json.loads(UAE.read_text())
    scan=[dict(match_id=f['match_id'],research_identity=f['research_identity'],
               kickoff_datetime_utc=f['kickoff_datetime_utc'],status='not_started',date_missing_from_provider=False,division=1)
          for f in d['fixtures']]
    for i in (2,5,6):
        scan[i]['kickoff_datetime_utc']=(datetime.fromisoformat(scan[i]['kickoff_datetime_utc'].replace('Z','+00:00'))-timedelta(minutes=15)).isoformat()
    r=dict(status='fresh',rows=[dict(v,missing=['league_fixture_verification']) for v in scan])
    return r,dict(fixture_checks=[]),scan


class CalendarReviewTests(unittest.TestCase):
    def test_exact_four_verified_three_held(self):
        r,registry,scan=inputs();apply(r,registry,scan,NOW)
        self.assertEqual(r['reviewed_league_calendar']['counts'],{'fixture_verified':4,'kickoff_disagreement':3})
        self.assertEqual(len(registry['fixture_checks']),4)
        self.assertTrue(verified_fixture(scan[0],registry['fixture_checks'][0],NOW))
        self.assertEqual(r['rows'][2]['fixture_hold']['status'],'official_kickoff_disagreement')
        self.assertEqual(r['rows'][2]['kickoff_datetime_utc'],scan[2]['kickoff_datetime_utc'])
        apply(r,registry,scan,NOW)
        self.assertEqual(len(registry['fixture_checks']),4)

    def test_provider_correction_releases_calendar_hold(self):
        r,registry,scan=inputs()
        d=json.loads(UAE.read_text());scan[2]['kickoff_datetime_utc']=d['fixtures'][2]['kickoff_datetime_utc']
        r['rows'][2]['kickoff_datetime_utc']=scan[2]['kickoff_datetime_utc']
        apply(r,registry,scan,NOW)
        self.assertNotIn('fixture_hold',r['rows'][2])
        self.assertEqual(r['reviewed_league_calendar']['counts']['fixture_verified'],5)

    def test_ambiguous_and_expired_fail_closed(self):
        r,registry,scan=inputs();apply(r,registry,scan+scan[:1],NOW)
        self.assertEqual(r['reviewed_league_calendar']['counts']['identity_unconfirmed'],1)
        r,registry,scan=inputs();apply(r,registry,scan,NOW+timedelta(days=8))
        self.assertEqual(registry['fixture_checks'],[])
        self.assertNotIn('reviewed_league_calendar',r)

    def test_scottish_europe_boundary_requires_exact_season_and_source(self):
        from experiments.academy.context_v3 import verified_rule_source, SPFL_EUROPE_SOURCE
        from experiments.academy.official_fixtures_v3 import stake_boundaries, RULES_SOURCE
        self.assertIn({'rank':3,'kind':'conference'},stake_boundaries())
        snapshot=dict(league_id='l_1LMdEO',season='2026/2027',division=1,rules_source=RULES_SOURCE,
                      european_rules_source=SPFL_EUROPE_SOURCE,boundaries=stake_boundaries())
        self.assertTrue(verified_rule_source(snapshot,NOW))
        self.assertFalse(verified_rule_source(dict(snapshot,season='2027/2028'),NOW))
        self.assertFalse(verified_rule_source(dict(snapshot,european_rules_source=None),NOW))
        self.assertFalse(verified_rule_source(dict(snapshot,boundaries=[{'rank':4,'kind':'conference'}]),NOW))
