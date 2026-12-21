import copy,unittest
from datetime import timedelta
from test_academy_prospective import NOW, inputs, source_review
from experiments.academy.d2_prospective import empty_state,empty_reviews,capture,report,key,context,PROTOCOL
from experiments.academy.promotion import D2_LEAGUES, classify_d2, indicative_level, structurally_eligible
from experiments.model_validation import ldem_shadow
from app.academy_report import d2_report_status
from experiments.academy.d2_scope import DOCUMENTARY, review_scope, target_constraints
from experiments.academy.structural_evidence import scope_pending

L='l_4DWyTT'

def get_row(data):
    s=ldem_shadow.empty_state()
    ldem_shadow.capture(s,*data,{'reviews':{}},'b'*40,'a'*40,NOW)
    return next(iter(s['observations'].values()))

def dossier(row,method='ldem',side='away',target_level='TOP2',opponent_level='TOP4'):
    r=source_review(row);ident=row['research_identity'];e=dict(r['claims'][0]);base={k:e[k] for k in ('source_url','reason','reviewer','published_date')}
    t,o=('h','a') if side=='home' else ('a','h');profiles={};seasonal=[]
    for team,level,previous in ((t,target_level,1),(o,opponent_level,3)):
        profiles[team]=dict(base,protocol=PROTOCOL,team=team,league=L,season=2026,previous_division=previous,corroborated_level=level,
            budget_evidence=base,ambition_evidence=base,rules_evidence=base,transition_evidence=base,transition_level_evidence=base,promotion_eligible=True,eligibility_evidence=base)
        for y in range(2021,2026):
            seasonal.append(dict(base,protocol=PROTOCOL,team=team,league=L,season=y,level=level,completed_season=True,
                source_division=previous if y==2025 else 2,division_evidence=base,equivalence_evidence=base,rules_evidence=base,
                maintenance_attested=level=='TOP4',budget_evidence=base,ambition_evidence=base))
    criteria=('relative_strength','stake','favorite_scoring_capacity','outsider_offensive_behaviour','outsider_goal_distribution') if method=='ldem' else ('relative_strength','stake','appropriate_opponent','opponent_defensive_weakness')
    r.update(protocol=PROTOCOL,method=method,side=side,seasonal=seasonal,profiles=profiles,checklist=copy.deepcopy(row['checklist']),fixture_evidence=dict(base,confirmed=True,kickoff_datetime_utc=row['kickoff_datetime_utc'],research_identity=ident),
        claims=[dict(e,team='h' if k.startswith('outsider_') else t,criterion=k,kind='promotion',promotion_route='direct') for k in criteria])
    return r

def enroll(s,d,r=None,now=NOW):
    return capture(s,*d,{'protocol':PROTOCOL,'reviews':r or {}},'b'*40,'a'*40,now)

class PromotionTest(unittest.TestCase):
    def test_indicative_not_automatic(self):
        self.assertEqual(indicative_level(1),['TOP1','TOP2']);self.assertEqual(indicative_level(3),['TOP4'])
        self.assertIsNone(classify_d2([],{},'a',L,2026,'2026-12-21'))
        d=inputs(league=L);r=dossier(get_row(d));self.assertEqual(classify_d2(r['seasonal'],r['profiles']['a'],'a',L,2026,'2026-12-21'),'TOP2')
        for field in ('transition_level_evidence','budget_evidence','ambition_evidence','rules_evidence','eligibility_evidence','promotion_eligible'):
            b=copy.deepcopy(r);b['profiles']['a'].pop(field)
            self.assertIsNone(classify_d2(b['seasonal'],b['profiles']['a'],'a',L,2026,'2026-12-21'))
        b=copy.deepcopy(r);b['seasonal'][4].pop('equivalence_evidence');self.assertIsNone(classify_d2(b['seasonal'],b['profiles']['a'],'a',L,2026,'2026-12-21'))
        b=copy.deepcopy(r);b['seasonal'][0]['level']='OTHER';b['seasonal'][1]['level']='OTHER';self.assertIsNone(classify_d2(b['seasonal'],b['profiles']['a'],'a',L,2026,'2026-12-21'))
    def test_venue_rules_unchanged(self):
        for level in ('TOP1','TOP2','TOP3','TOP4'):
            self.assertTrue(structurally_eligible(level,'OTHER','home'))
            self.assertEqual(structurally_eligible(level,'OTHER','away'),level in ('TOP1','TOP2'))
        self.assertTrue(structurally_eligible('TOP4','TOP4','home'))
        self.assertFalse(structurally_eligible('TOP2','TOP2','home'))
    def test_queue_and_separate_settlement(self):
        d=inputs(league=L);row=get_row(d);state=empty_state();q=enroll(state,d)
        self.assertEqual(len(q['queue']['ldem']),1);self.assertEqual(len(q['queue']['team_goal']),1);self.assertEqual(state['observations'],{})
        reviews={key(row,m,'away'):dossier(row,m) for m in ('ldem','team_goal')}
        self.assertEqual(enroll(state,d,reviews)['new'],2);self.assertEqual(enroll(state,d,reviews)['new'],0)
        d[1]['evaluations'].append({'match_id':'new','scanner':'BTTS','status':'settled','kickoff_datetime_utc':'2026-12-21T12:00:00Z','settled_at':'2026-12-21T14:00:00Z','final_score':{'home':0,'away':1}})
        result=report(state,d[1],NOW+timedelta(hours=5),q)
        self.assertEqual(result['methods']['ldem']['strict']['lost'],1);self.assertEqual(result['methods']['team_goal']['strict']['won'],1)
        self.assertEqual(result['methods']['team_goal']['by_league']['en.2']['won'],1)
        self.assertEqual(result['production_selections'],0)
    def test_no_d1_d3_or_early_freeze(self):
        for league in ['l_4WFCIZ','l_0ahLw8','l_1W6idJ']:
            d=inputs(league=league);q=enroll(empty_state(),d);self.assertEqual(q['coverage'],0)
        d=inputs(league=L);d[0]['all_matches'][0]['kickoff_datetime_utc']='2026-12-22T12:00:00Z';s=empty_state();q=enroll(s,d);self.assertEqual(len(q['queue']['ldem']),1);self.assertEqual(len(s['observations']),0)
    def test_review_gates(self):
        d=inputs(league=L);row=get_row(d);r=dossier(row)
        self.assertIsNotNone(context(row,'ldem','away',r,NOW))
        for field in ('fixture_evidence','checklist','profiles','seasonal','claims'):
            bad=copy.deepcopy(r);bad.pop(field);self.assertIsNone(context(row,'ldem','away',bad,NOW))
        bad=copy.deepcopy(r);bad['claims'][1]['kind']='champions_league';self.assertIsNone(context(row,'ldem','away',bad,NOW))
        bad=copy.deepcopy(r);bad['claims'][1].pop('promotion_route');self.assertIsNone(context(row,'ldem','away',bad,NOW))
        self.assertIsNone(context(row,'ldem','away',dossier(row,target_level='TOP3'),NOW))
        self.assertIsNone(context(row,'team_goal','away',dossier(row,'team_goal',target_level='TOP4',opponent_level='OTHER'),NOW))
        self.assertIsNone(context(row,'ldem','away',r,NOW+timedelta(hours=1,minutes=55)))
    def test_new_rosters_are_review_only(self):
        def replace(obj, aliases):
            if isinstance(obj,dict):return {aliases.get(k,k):replace(v,aliases) for k,v in obj.items()}
            if isinstance(obj,list):return [replace(v,aliases) for v in obj]
            return aliases.get(obj,obj) if isinstance(obj,str) else obj
        for lid,info in DOCUMENTARY.items():
            home,away=list(info['roster'])[:2]
            data=tuple(replace(obj,{'h':home,'a':away,'GER':info['country']}) for obj in inputs(league=lid))
            state=empty_state();q=enroll(state,data)
            self.assertEqual(q['coverage'],1)
            self.assertEqual(len(q['queue']['ldem']),1)
            self.assertEqual(len(q['queue']['team_goal']),1)
            self.assertEqual(q['queue']['ldem'][0]['status'],'documentary_only_pending_top_dossier')
            self.assertEqual(state['observations'],{})
            if lid=='l_49KZaB':
                self.assertFalse(q['queue']['ldem'][0]['current_rule_constraints']['ordinary_sporting_survival_stake_available'])
            else:
                self.assertIsNone(q['queue']['ldem'][0]['current_rule_constraints'])
            self.assertNotIn(lid, D2_LEAGUES)
            ident=q['queue']['ldem'][0]['research_identity']
            self.assertEqual(review_scope(ident,'2026-12-21'),'documentary_only')
            self.assertIsNone(review_scope(ident,'2026-12-20'))
            self.assertIsNone(review_scope(dict(ident,season='2027/2028'),'2027-12-21'))
            self.assertIsNone(review_scope(dict(ident,home_team_id='unknown'),'2026-12-21'))
            self.assertEqual(scope_pending(ident)['division'],info['division'])
            self.assertEqual(report(state,data[1],NOW,q)['methods']['ldem']['by_league'][info['division']]['total'],0)
        self.assertEqual(enroll(empty_state(),inputs(league='l_49KZaB'))['coverage'],0)
        self.assertEqual(scope_pending({'league_id':'l_49KZaB'})['division'],'nl.2')

    def test_dutch_negative_rules_are_season_and_team_specific(self):
        ident=dict(league_id='l_49KZaB',season='2026/2027',home_team_id='t_1L1Qfc',away_team_id='t_0y7ALv')
        senior=target_constraints(ident,'home','2026-12-21')
        reserve=target_constraints(ident,'away','2026-12-21')
        self.assertIsNone(senior['promotion_eligible'])
        self.assertFalse(senior['ordinary_sporting_survival_stake_available'])
        self.assertFalse(reserve['promotion_eligible'])
        self.assertFalse(reserve['promotion_playoff_eligible'])
        self.assertEqual(reserve['blocked_current_protocol_levels'],['TOP1','TOP2','TOP3'])
        self.assertIsNone(reserve['ordinary_sporting_survival_stake_available'])
        self.assertIsNone(target_constraints(ident,'away','2027-07-01'))
        self.assertIsNone(target_constraints(ident,'away','2026-12-20'))
        self.assertIsNone(target_constraints(dict(ident,season='2027/2028'),'away','2026-12-21'))
        self.assertIsNone(target_constraints(dict(ident,away_team_id='unknown'),'away','2026-12-21'))

    def test_stale_report(self):
        d=inputs(league=L);s=empty_state();q=enroll(s,d);r=report(s,d[1],NOW,q)
        self.assertEqual(d2_report_status(r,NOW)['queue_status'],'ok')
        self.assertEqual(d2_report_status(r,NOW+timedelta(minutes=46))['queue_status'],'stale')

