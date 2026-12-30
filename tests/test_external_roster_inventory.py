import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from experiments.academy import external_roster_inventory as inventory
from experiments.academy.structural_coverage_v3 import build
from experiments.academy.structural_dossiers_v3 import ROOT

class ExternalRosterInventoryTests(unittest.TestCase):
    def scope(self):
        return {'rows':[dict(country=c,division=1,provider_id='test_'+c,
                             status='provider_candidate_with_matches') for c in inventory.CONTRACTS]}
    def test_eight_rosters_and_no_inferred_classification(self):
        r=inventory.summarize(ROOT,self.scope(),[],'2026-12-30')
        self.assertEqual((len(r['leagues']),r['documented_clubs'],r['official_source_clubs'],
                          r['secondary_source_clubs'],r['clubs_with_five_archived_d1_seasons']),(8,148,132,16,81))
        for l in r['leagues']:
            self.assertFalse(l['production_activation'])
            self.assertEqual(len(l['clubs']),l['documented_clubs'])
            for c in l['clubs']:
                self.assertIsNone(c['provider_binding'])
                self.assertIsNone(c['classification'])
                self.assertFalse(c['match_admission'])
        dz=next(l for l in r['leagues'] if l['country']=='DZ')
        self.assertFalse(dz['official_source'])
        mb=next(c for c in dz['clubs'] if c['source_name']=='MB Rouissat')
        self.assertEqual(mb['archived_d1_ranks'],[])
    def test_cutoff_exclusion_and_no_double_count(self):
        self.assertEqual(inventory.summarize(ROOT,self.scope(),[],'2026-12-29')['documented_clubs'],0)
        scope=self.scope()
        next(r for r in scope['rows'] if r['country']=='WA')['status']='excluded_by_user'
        r=inventory.summarize(ROOT,scope,[dict(country='CY',division=1,status='observed_cache_roster')],'2026-12-30')
        self.assertEqual(r['documented_clubs'],118)
        self.assertNotIn('CY',[l['country'] for l in r['leagues']])
        self.assertNotIn('WA',[l['country'] for l in r['leagues']])
    def test_stale_cache_only_documents_rosters(self):
        now=datetime(2026,12,30,9,tzinfo=timezone.utc)
        r=build(self.scope(),{},now)
        self.assertEqual(r['status'],'unavailable')
        self.assertEqual(r['resolved_profiles'],0)
        self.assertEqual(r['external_roster_inventory']['documented_clubs'],148)
        self.assertFalse(r['production_activation'])
    def test_public_archive_malformed_or_duplicate_is_held(self):
        reg=json.loads((ROOT/inventory.ARCHIVE).read_text())
        for corrupt in ('duplicate','source','future'):
            altered=copy.deepcopy(reg)
            cy=next(l for l in altered['leagues'] if l['country']=='CY')
            if corrupt=='duplicate':
                cy['clubs'][1]=copy.deepcopy(cy['clubs'][0])
            elif corrupt=='source':
                cy['source_url']='https://example.com/'
            else:
                cy['source_date']='2027-01-01'
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                (root/'docs').mkdir()
                (root/inventory.ARCHIVE).write_text(json.dumps(altered))
                (root/'experiments').symlink_to(ROOT/'experiments', target_is_directory=True)
                r=inventory.summarize(root,self.scope(),[],'2026-12-30')
                self.assertEqual(r['documented_clubs'],134,corrupt)
