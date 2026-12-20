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
