import unittest
from unittest.mock import patch
from test_academy_prospective import NOW, inputs, enroll
from experiments.academy.d1_scope import DOCUMENTARY, review_scope
from experiments.academy.prospective import empty_state
from experiments.academy.team_goal_prospective import empty as top_empty, capture as top_capture, PROTOCOL
from experiments.academy.structural_evidence import load_registry,negative_top_evidence

L='l_49Zmno'
H,A='t_4eCFHQ','t_0b9L5I'

def replace(obj, aliases):
    if isinstance(obj,dict):return {aliases.get(k,k):replace(v,aliases) for k,v in obj.items()}
    if isinstance(obj,list):return [replace(v,aliases) for v in obj]
    return aliases.get(obj,obj) if isinstance(obj,str) else obj

def dk_inputs(h=H,a=A):
    return tuple(replace(obj,{'h':h,'a':a,'GER':'DEN'}) for obj in inputs(league=L))

class D1ScopeTest(unittest.TestCase):
    def test_roster_and_aggregate_check(self):
        info=DOCUMENTARY[L]
        self.assertEqual(set(info['roster']),set(info['aggregate_comparison']))
        self.assertEqual(len(info['roster']),12)
        agg=info['aggregate_comparison'].values()
        self.assertEqual(sum(m for m,*_ in agg),204)
        self.assertEqual(sum(gf for _,gf,*_ in agg),sum(ga for _,_,ga,*_ in agg))
        self.assertTrue(all(abs(p-gf/m)<=0.0005 and abs(q-ga/m)<=0.0005 for m,gf,ga,p,q in agg))
    def test_dated_identity(self):
        idn=dict(league_id=L,season='2026/2027',home_team_id=H,away_team_id=A)
        self.assertEqual(review_scope(idn,'2026-12-21')['status'],'documentary_only')
        for bad,day in [(dict(idn,away_team_id='unknown'),'2026-12-21'),(idn,'2026-12-20'),(idn,'2027-07-01'),(dict(idn,season='2027/2028'),'2027-08-01')]:
            self.assertEqual(review_scope(bad,day)['status'],'unverified_identity')
        self.assertIsNone(review_scope(dict(idn,league_id='other'),'2026-12-21'))
    def test_both_prospective_methods_mark_and_hold_documentary_scope(self):
        data=dk_inputs()
        state=empty_state()
        with patch('experiments.academy.prospective.context',side_effect=AssertionError('strict review called')):
            q=enroll(state,data)
        self.assertEqual(q['new_context'],0)
        self.assertEqual(q['review_queue']['rows'][0]['status'],'documentary_only_pending_top_dossier')
        self.assertIsNone(next(iter(state['observations'].values()))['context'])
        top=top_empty()
        with patch('experiments.academy.team_goal_prospective.context',side_effect=AssertionError('strict review called')):
            q=top_capture(top,*data,{'protocol':PROTOCOL,'reviews':{}},'b'*40,'a'*40,NOW)
        self.assertEqual(q['rows'][0]['division_status'],'mapped_d1_documentary_only')
        self.assertEqual(top['observations'],{})
        self.assertEqual(top_capture(top,*dk_inputs(a='unknown'),{'protocol':PROTOCOL,'reviews':{}},'b'*40,'a'*40,NOW)['coverage'],0)
    def test_belgium_and_switzerland_new_review_only(self):
        for league,country,home,away,count in [
            ('l_2L6d1F','BEL','t_1mTmMO','t_3F5Qx8',18),
            ('l_4d6Bwl','SUI','t_2wHnOW','t_0nmcie',12),
        ]:
            with self.subTest(league=league):
                self.assertEqual(len(DOCUMENTARY[league]['roster']),count)
                ident=dict(league_id=league,season='2026/2027',home_team_id=home,away_team_id=away)
                self.assertEqual(review_scope(ident,'2026-12-21')['status'],'documentary_only')
                self.assertEqual(review_scope(dict(ident,away_team_id='unknown'),'2026-12-21')['status'],'unverified_identity')
                data=tuple(replace(obj,{'h':home,'a':away,'GER':country}) for obj in inputs(league=league))
                s=empty_state()
                with patch('experiments.academy.prospective.context',side_effect=AssertionError('strict review called')):
                    q=enroll(s,data)
                self.assertEqual(q['new_context'],0)
                if country=='BEL':
                    dossier=q['review_queue']['documented_exclusions'][0]
                    self.assertEqual(dossier['status'],'documented_non_top12')
                else:
                    dossier=q['review_queue']['rows'][0]
                    self.assertEqual(dossier['status'],'documentary_only_pending_top_dossier')
                self.assertEqual(dossier['priority_structural_dossier']['method'],'ldem')
                self.assertFalse(dossier['priority_structural_dossier']['admission_authorized'])
                self.assertIsNone(next(iter(s['observations'].values()))['context'])
                top=top_empty()
                with patch('experiments.academy.team_goal_prospective.context',side_effect=AssertionError('strict review called')):
                    q=top_capture(top,*data,{'protocol':PROTOCOL,'reviews':{}},'b'*40,'a'*40,NOW)
                self.assertEqual(q['rows'][0]['division_status'],'mapped_d1_documentary_only')
                self.assertEqual(q['rows'][0]['priority_structural_dossier']['method'],'team_goal')
                self.assertFalse(q['rows'][0]['priority_structural_dossier']['admission_authorized'])
                if country=='BEL':
                    for r in q['rows']:
                        if r['side']=='away':self.assertEqual(r['status'],'documented_non_top12')
                self.assertEqual(top['observations'],{})

    def test_portugal_roster_discrepancy_and_both_methods_guard(self):
        league='l_4QexZg';home='t_0dVrhE';away='t_0Mzm1V'
        info=DOCUMENTARY[league]
        self.assertEqual(len(info['roster']),18)
        self.assertFalse(info['aggregate_goals_checked'])
        ident=dict(league_id=league,season='2026/2027',home_team_id=home,away_team_id=away)
        scope=review_scope(ident,'2026-12-21')
        self.assertEqual(scope['aggregate_validation_status'],'known_discrepancy')
        self.assertEqual(scope['aggregate_discrepancies'][0]['team_id'],away)
        self.assertEqual(review_scope(dict(ident,away_team_id='unknown'),'2026-12-21')['status'],'unverified_identity')
        data=tuple(replace(obj,{'h':home,'a':away,'GER':'POR'}) for obj in inputs(league=league))
        s=empty_state()
        with patch('experiments.academy.prospective.context',side_effect=AssertionError('strict review called')):
            q=enroll(s,data)
        self.assertEqual(q['new_context'],0)
        self.assertEqual(q['review_queue']['rows'][0]['status'],'documentary_only_pending_top_dossier')
        self.assertIsNone(next(iter(s['observations'].values()))['context'])
        top=top_empty()
        with patch('experiments.academy.team_goal_prospective.context',side_effect=AssertionError('strict review called')):
            q=top_capture(top,*data,{'protocol':PROTOCOL,'reviews':{}},'b'*40,'a'*40,NOW)
        self.assertEqual(q['rows'][0]['division_status'],'mapped_d1_documentary_only')
        self.assertEqual(top['observations'],{})
    def test_portugal_three_new_negative_dossiers(self):
        reg=load_registry()
        for tid in ('t_2JgxI7','t_4JHbKY','t_191XJT'):
            ident=dict(league_id='l_4QexZg',season='2026/2027',away_team_id=tid)
            self.assertIsNone(negative_top_evidence(ident,reg,'2026-12-20'))
            result=negative_top_evidence(ident,reg,'2026-12-21')
            self.assertEqual(result['lower_division_seasons'],2)
            self.assertNotIn('level',result)
    def test_netherlands_all_teams_matching_aggregate_not_strict(self):
        league='l_4H43wr';info=DOCUMENTARY[league]
        self.assertEqual(len(info['roster']),18)
        self.assertEqual(set(info['roster']),set(info['aggregate_comparison']))
        agg=info['aggregate_comparison'].values()
        self.assertEqual(sum(m for m,*_ in agg),302)
        self.assertEqual(sum(gf for _,gf,*_ in agg),550)
        self.assertEqual(sum(ga for _,_,ga,*_ in agg),550)
        self.assertTrue(all(abs(p-gf/m)<=0.0005000001 and abs(q-ga/m)<=0.0005000001 for m,gf,ga,p,q in agg))
        home,away='t_1jOgDP','t_3t08JG'
        ident=dict(league_id=league,season='2026/2027',home_team_id=home,away_team_id=away)
        self.assertEqual(review_scope(ident,'2026-12-21')['aggregate_validation_status'],'aggregate_matched')
        data=tuple(replace(obj,{'h':home,'a':away,'GER':'NED'}) for obj in inputs(league=league))
        s=empty_state()
        with patch('experiments.academy.prospective.context',side_effect=AssertionError('strict review called')):
            q=enroll(s,data)
        self.assertEqual(q['new_context'],0)
        self.assertEqual(q['review_queue']['rows'][0]['status'],'documentary_only_pending_top_dossier')
        self.assertIsNone(next(iter(s['observations'].values()))['context'])
        top=top_empty()
        with patch('experiments.academy.team_goal_prospective.context',side_effect=AssertionError('strict review called')):
            q=top_capture(top,*data,{'protocol':PROTOCOL,'reviews':{}},'b'*40,'a'*40,NOW)
        self.assertEqual(q['rows'][0]['division_status'],'mapped_d1_documentary_only')
        self.assertEqual(top['observations'],{})
    def test_netherlands_four_negative_dossiers(self):
        reg=load_registry()
        for tid in ('t_0aaGiw','t_0xzKwf','t_0OrDTY','t_0Y6Ely'):
            ident=dict(league_id='l_4H43wr',season='2026/2027',away_team_id=tid)
            self.assertIsNone(negative_top_evidence(ident,reg,'2026-12-20'))
            result=negative_top_evidence(ident,reg,'2026-12-21')
            self.assertEqual(result['lower_division_seasons'],2)
            self.assertNotIn('level',result)
    def test_seven_negative_top12_dossiers_not_positive_assignments(self):
        r=load_registry(); dk=[x for x in r['records'] if x['league_id']==L]
        self.assertEqual(len(dk),7)
        for record in dk:
            ident=dict(league_id=L,season='2026/2027',away_team_id=record['team_id'])
            self.assertIsNone(negative_top_evidence(ident,r,'2026-12-20'))
            out=negative_top_evidence(ident,r,'2026-12-21')
            self.assertEqual(out['incompatible_seasons'],2)
            self.assertNotIn('level',out)
        for tid in (H,A):
            self.assertIsNone(negative_top_evidence(dict(league_id=L,season='2026/2027',away_team_id=tid),r,'2026-12-21'))


    def test_belgian_and_swiss_aggregate_and_event_witness(self):
        for league,matches,goals in [('l_2L6d1F',135,434),('l_4d6Bwl',107,390)]:
            info=DOCUMENTARY[league]
            self.assertTrue(info['aggregate_goals_checked'])
            self.assertEqual(set(info['roster']),set(info['aggregate_comparison']))
            vals=info['aggregate_comparison'].values()
            self.assertEqual(sum(m for m,*_ in vals),matches*2)
            self.assertEqual(sum(gf for _,gf,*_ in vals),goals)
            self.assertEqual(sum(ga for _,_,ga,*_ in vals),goals)
            self.assertTrue(all(abs(p-gf/m)<=.0005000001 and abs(q-ga/m)<=.0005000001 for m,gf,ga,p,q in vals))
            self.assertFalse(info['event_review']['independent_fixture_event_audit'])
        event=DOCUMENTARY['l_4d6Bwl']['event_review']
        self.assertEqual(event['provider_invalid'],1)
        self.assertEqual(event['official_witness']['score'],'2-1')
        self.assertEqual(event['official_witness']['half_time'],'0-0')
