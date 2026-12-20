import copy,unittest
from datetime import timedelta
from test_academy_prospective import NOW, inputs, source_review
from test_academy_d2_prospective import get_row
from experiments.academy.team_goal_prospective import empty,context,capture,report,PROTOCOL
from experiments.academy.d2_prospective import key
from app.academy_report import top_v2_report_status

L='l_4WFCIZ'

def dossier(row,side='away',level='TOP2'):
    r=source_review(row);ident=row['research_identity'];e=dict(r['claims'][0]);base={k:e[k] for k in ('source_url','reason','reviewer','published_date')}
    t,o=('h','a') if side=='home' else ('a','h');seasonal=[]
    for team,l in ((t,level),(o,'TOP4')):
        for y in range(2021,2026):seasonal.append(dict(base,team=team,league=L,season=y,level=l,completed_season=True,budget_evidence=base,ambition_evidence=base,maintenance_attested=l=='TOP4'))
    r.update(protocol=PROTOCOL,method='team_goal',side=side,seasonal=seasonal,checklist=copy.deepcopy(row['checklist']),fixture_evidence=dict(base,confirmed=True,division=1,competition_type='league',kickoff_datetime_utc=row['kickoff_datetime_utc'],research_identity=ident),claims=[dict(e,team=t,criterion=k,kind='title') for k in ('relative_strength','stake','appropriate_opponent','opponent_defensive_weakness')])
    return r

def enroll(s,d,r=None,now=NOW):return capture(s,*d,{'protocol':PROTOCOL,'reviews':r or {}},'b'*40,'a'*40,now)

class TopV2Test(unittest.TestCase):
    def test_queue_and_settlement(self):
        d=inputs(league=L);row=get_row(d);s=empty();q=enroll(s,d)
        self.assertEqual(len(q['rows']),1);self.assertEqual(len(s['observations']),0)
        r=dossier(row);self.assertIsNotNone(context(row,'away',r,NOW))
        self.assertEqual(enroll(s,d,{key(row,'team_goal','away'):r})['new'],1)
        self.assertEqual(enroll(s,d,{key(row,'team_goal','away'):r})['new'],0)
        self.assertEqual(report(s,d[1],NOW,q)['strict']['pending'],1)
        d[1]['evaluations'].append({'match_id':'new','scanner':'BTTS','status':'settled','kickoff_datetime_utc':'2026-12-21T12:00:00Z','settled_at':'2026-12-21T14:00:00Z','final_score':{'home':0,'away':1}})
        result=report(s,d[1],NOW+timedelta(hours=5),q)
        self.assertEqual(result['strict']['won'],1);self.assertEqual(result['production_selections'],0)
    def test_gates(self):
        d=inputs(league=L);row=get_row(d);r=dossier(row)
        for field in ('fixture_evidence','checklist','seasonal','claims'):
            b=copy.deepcopy(r);b.pop(field);self.assertIsNone(context(row,'away',b,NOW))
        b=copy.deepcopy(r);b['fixture_evidence']['division']=2;self.assertIsNone(context(row,'away',b,NOW))
        b=copy.deepcopy(r);b['seasonal'][0].pop('budget_evidence');self.assertIsNone(context(row,'away',b,NOW))
        self.assertIsNone(context(row,'away',dossier(row,level='TOP3'),NOW))
        self.assertIsNone(context(row,'away',r,NOW+timedelta(hours=1,minutes=55)))
        for l in ('l_4DWyTT','l_0ahLw8','l_1W6idJ','l_3CB6qX'):self.assertEqual(enroll(empty(),inputs(league=l))['coverage'],0)
    def test_early_or_stale(self):
        d=inputs(league=L);s=empty();q=enroll(s,d);r=report(s,d[1],NOW,q)
        self.assertEqual(top_v2_report_status(r,NOW)['queue_status'],'ok')
        self.assertEqual(top_v2_report_status(r,NOW+timedelta(minutes=46))['queue_status'],'stale')
        d[0]['all_matches'][0]['kickoff_datetime_utc']='2026-12-22T12:00:00Z';s=empty();self.assertEqual(len(enroll(s,d)['rows']),1);self.assertFalse(s['observations'])
