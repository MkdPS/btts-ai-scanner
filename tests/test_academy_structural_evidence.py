import copy
import unittest
from experiments.academy.structural_evidence import load_registry,negative_top_evidence

class DocumentaryEvidenceTest(unittest.TestCase):
    def test_exact_identity_and_completed_seasons(self):
        r=load_registry(); identity={'league_id':'l_4QexZg','away_team_id':'t_4gF23N','season':'2026/2027'}
        out=negative_top_evidence(identity,r,'2026-12-20')
        self.assertEqual(out['lower_division_seasons'],5)
        self.assertIsNone(negative_top_evidence(identity,r,'2026-12-19'))
        self.assertIsNone(negative_top_evidence(dict(identity,away_team_id='other'),r,'2026-12-20'))
        self.assertIsNone(negative_top_evidence(dict(identity,season='2027/2028'),r,'2026-12-20'))
        bad=copy.deepcopy(r);bad['records'][0]['records'][0]['source_url']='https://example.com'
        self.assertIsNone(negative_top_evidence(identity,bad,'2026-12-20'))
        bad=copy.deepcopy(r);bad['records'][0]['records'].pop()
        self.assertIsNone(negative_top_evidence(identity,bad,'2026-12-20'))

    def test_partial_witnesses_refute_four_of_five_without_positive_classification(self):
        r=load_registry()
        for dossier in r['records'][1:]:
            idn={'league_id':dossier['league_id'],'away_team_id':dossier['team_id'],'season':'2026/2027'}
            cutoff=dossier['reviewed_date']
            out=negative_top_evidence(idn,r,cutoff)
            self.assertEqual(out['incompatible_seasons'],len(dossier['witnesses']))
            b=copy.deepcopy(r);record=next(d for d in b['records'] if d['team_id']==idn['away_team_id']);record['witnesses']=record['witnesses'][:1]
            self.assertIsNone(negative_top_evidence(idn,b,cutoff))
            b=copy.deepcopy(r);record=next(d for d in b['records'] if d['team_id']==idn['away_team_id']);record['witnesses'][1]['season']=record['witnesses'][0]['season']
            self.assertIsNone(negative_top_evidence(idn,b,cutoff))
            b=copy.deepcopy(r);record=next(d for d in b['records'] if d['team_id']==idn['away_team_id']);record['witnesses'][0]['source_url']='https://example.org/other'
            self.assertIsNone(negative_top_evidence(idn,b,cutoff))

    def test_scotland_bottom_six_only_negative_top12(self):
        r=load_registry()
        identity={'league_id':'l_1LMdEO','away_team_id':'t_2pkWY0','season':'2026/2027'}
        self.assertIsNone(negative_top_evidence(identity,r,'2026-12-20'))
        out=negative_top_evidence(identity,r,'2026-12-21')
        self.assertEqual(out['status'],'documented_non_top12')
        self.assertEqual(out['incompatible_seasons'],2)
        self.assertEqual(out['lower_division_seasons'],0)
        self.assertIsNone(negative_top_evidence(dict(identity,away_team_id='t_2UPrdj'),r,'2026-12-21'))
        self.assertNotIn('level',out)

    def test_postponement_exact_identity_time_and_review_date(self):
        from datetime import datetime,timezone
        from experiments.academy.structural_evidence import fixture_hold,scope_pending
        r=load_registry();row=r['fixture_holds'][0]
        now=datetime(2026,12,20,20,tzinfo=timezone.utc)
        self.assertEqual(fixture_hold(row,r,now)['status'],'postponed')
        self.assertIsNone(fixture_hold(dict(row,kickoff_datetime_utc='2026-12-23T17:30:00Z'),r,now))
        self.assertIsNone(fixture_hold(dict(row,match_id='different'),r,now))
        self.assertIsNone(fixture_hold(row,r,datetime(2026,12,19,20,tzinfo=timezone.utc)))
        self.assertEqual(scope_pending({'league_id':'l_4DWyTT'})['division'],'en.2')
        self.assertEqual(scope_pending({'league_id':'l_0ahLw8'})['division'],'en.3')
        self.assertIsNone(scope_pending({'league_id':'l_4WFCIZ'}))
        self.assertEqual(scope_pending({'league_id':'l_3CB6qX'})['division'],'sa.2')
        self.assertEqual(scope_pending({'league_id':'l_1BFfna'})['division'],'unconfirmed')
