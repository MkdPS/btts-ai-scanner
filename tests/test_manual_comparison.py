import unittest
from experiments.academy.manual_comparison import compare

PICK = dict(match_id='m', kickoff_datetime_utc='2027-01-03T19:00:00+00:00',
            research_identity=dict(league_id='l', season='s', home_team_id='h', away_team_id='a'),
            method='team_goal', side='home')
TRACE = {k: v for k, v in PICK.items() if k not in ('method', 'side')}


def report(*fixtures, rows=()):
    return dict(status='fresh', rows=list(rows), factual_audit=dict(schema='academy-v3-factual-audit-v1',
                                                                    fixtures=list(fixtures)))


class ManualComparisonTests(unittest.TestCase):
    def test_exact_factual_failure_and_unknown(self):
        t = dict(TRACE, status='evaluated', variants=[dict(method='team_goal', side='home', factual_status='failed',
                                                          failed=['setback'], unknown=['history'])])
        got = compare([PICK, PICK], report(t))
        self.assertEqual(got['counts'], {'factual_failed': 1, 'duplicate_manual_pick': 1})
        self.assertEqual(got['rows'][0]['unknown'], ['history'])
        self.assertFalse(got['admission_use'])

    def test_missing_trace_is_not_rejection(self):
        self.assertEqual(compare([PICK], dict(status='fresh'))['rows'][0]['status'], 'trace_unavailable')
        self.assertEqual(compare([PICK], report())['rows'][0]['status'], 'not_traced_in_snapshot')
        self.assertEqual(compare([PICK], dict(status='unavailable'))['rows'][0]['status'], 'snapshot_unavailable')

    def test_exact_identity_and_kickoff_and_duplicates(self):
        for t in (dict(TRACE, kickoff_datetime_utc='2027-01-04T19:00:00Z'),
                  dict(TRACE, research_identity=dict(PICK['research_identity'], league_id='other'))):
            self.assertEqual(compare([PICK], report(t))['rows'][0]['status'], 'ambiguous_or_mismatched_identity')
        self.assertEqual(compare([PICK], report(TRACE, TRACE))['rows'][0]['status'], 'ambiguous_or_mismatched_identity')

    def test_pass_is_context_review_not_admission(self):
        out = compare([PICK], report(rows=[dict(PICK, missing=['stake'])]))['rows'][0]
        self.assertEqual(out['status'], 'factual_pass_context_review')
        self.assertEqual(out['missing'], ['stake'])
        self.assertFalse(out['admission_use'])

    def test_non_evaluated_gate(self):
        out = compare([PICK], report(dict(TRACE, status='archive_cache_mismatch')))['rows'][0]
        self.assertEqual(out['fixture_status'], 'archive_cache_mismatch')
        self.assertEqual(out['status'], 'fixture_gate')

    def test_unmapped_and_wrong_method(self):
        out = compare([{}, dict(PICK, method='ldem', side='home')], report())
        self.assertEqual(out['counts'], {'invalid_or_unmapped': 2})
