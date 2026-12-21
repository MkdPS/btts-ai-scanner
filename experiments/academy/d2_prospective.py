"""Independent approved D2 promotion cohort for both Academy methods.

Read the verified, all-matches v1 input reconstruction (not its selections).
Preliminary facts are a worklist. Only same-day, exact, fully reviewed records
freeze; no backfill, no D1 changes, no outcome from missing review. D3/D4 stay out.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse,json
from app.prospective_audit import timestamp, _facts
from experiments.model_validation import ldem_shadow, shadow
from experiments.model_validation.ldem_research import basic_stats
from experiments.team_goal_a.backtest import Match
from .protocol import claim, evidence_ok
from .prospective import corrected
from .promotion import PROTOCOL, D2_LEAGUES, classify_d2, structurally_eligible
from .d2_scope import REVIEW_D2, review_scope, target_constraints

METHODS=('ldem','team_goal')
START=datetime(2026,12,20,21,11,tzinfo=timezone.utc)
LDEM_CONTEXT=('relative_strength','stake','favorite_scoring_capacity','outsider_offensive_behaviour','outsider_goal_distribution')
TOP_CONTEXT=('relative_strength','stake','appropriate_opponent','opponent_defensive_weakness')


def empty_state():
    return {'protocol':PROTOCOL,'observations':{}}


def empty_reviews():
    return {'protocol':PROTOCOL,'reviews':{}}


def key(row,method,side):
    return json.dumps([row['match_id'],method,side],separators=(',',':'))


def factual_candidates(row):
    e=row['checklist']['evidence']
    out=[]
    if corrected(row):out.append(('ldem','away'))
    for side,previous in [('home',e['home_last_five'][-1]),('away',e['away_last_match'])]:
        if (isinstance(previous,list) and len(previous)==4 and type(previous[1]) is bool
            and previous[1] is (side=='away') and all(type(x) is int and x>=0 for x in previous[2:])
            and previous[2]<=previous[3]):
            out.append(('team_goal',side))
    return out


def context(row,method,side,review,now):
    if not isinstance(review,dict) or (method,side) not in factual_candidates(row):return None
    ident=row['research_identity'];kick=timestamp(row['kickoff_datetime_utc']);checked=timestamp(review.get('reviewed_at'))
    if (ident['league_id'] not in D2_LEAGUES or not checked or not kick or not checked<=now<kick-timedelta(minutes=10)
        or checked.date()!=kick.date() or now.date()!=kick.date()
        or review.get('protocol')!=PROTOCOL or review.get('method')!=method or review.get('side')!=side
        or review.get('match_id')!=row['match_id'] or review.get('research_identity')!=ident
        or timestamp(review.get('kickoff_datetime_utc'))!=kick or review.get('checklist')!=row['checklist']
        or not isinstance(review.get('seasonal'),list) or not isinstance(review.get('profiles'),dict)
        or not isinstance(review.get('claims'),list)):
        return None
    try:year=int(ident['season'].split('/')[0])
    except (TypeError,ValueError,KeyError):return None
    day=kick.date().isoformat();lid=ident['league_id'];home=ident['home_team_id'];away=ident['away_team_id']
    target,opp=(home,away) if side=='home' else (away,home)
    fixture=Match(day,home,away,(0,0),None)
    levels={t:classify_d2(review['seasonal'],review['profiles'].get(t),t,lid,year,day) for t in (home,away)}
    if not structurally_eligible(levels[target],levels[opp],side):return None
    if method=='ldem' and (side!='away' or levels[target] not in ('TOP1','TOP2')):return None
    fixture_check=review.get('fixture_evidence')
    if (not evidence_ok(fixture_check,day) or fixture_check.get('confirmed') is not True
        or timestamp(fixture_check.get('kickoff_datetime_utc'))!=kick
        or fixture_check.get('research_identity')!=ident):return None
    claims=review['claims']
    for criterion in LDEM_CONTEXT if method=='ldem' else TOP_CONTEXT:
        team=home if criterion.startswith('outsider_') else target
        if claim(claims,fixture,lid,team,criterion) is not True:return None
    stake=next(r for r in claims if isinstance(r,dict) and (r.get('league'),r.get('day'),r.get('home'),r.get('away'),r.get('team'),r.get('criterion'))==(lid,day,home,away,target,'stake'))
    if stake.get('kind') not in ('title','promotion','survival'):return None
    if stake['kind']=='promotion' and stake.get('promotion_route') not in ('direct','playoff'):return None
    return {'admitted_at':now.isoformat(),'target_level':levels[target],'opponent_level':levels[opp],'review':review}


def validate(state):
    if not isinstance(state,dict) or state.get('protocol')!=PROTOCOL or not isinstance(state.get('observations'),dict):
        raise ValueError('Invalid D2 state; never reset')
    for k,item in state['observations'].items():
        row=item['source'];method=item['method'];side=item['side'];c=item['context']
        ldem_shadow.validate_state({'protocol':ldem_shadow.PROTOCOL,'observations':{shadow.state_key(row['match_id'],'BTTS'):row}})
        kick=timestamp(row['kickoff_datetime_utc']);cap=timestamp(row['captured_at']);at=timestamp(c['admitted_at']);hist=timestamp(row['history_generated_at'])
        if (k!=key(row,method,side) or cap<START or not cap<=at<kick or not hist.date()==cap.date()==kick.date()
            or row.get('context') is not None or context(row,method,side,c['review'],at)!=c):
            raise ValueError('Invalid frozen D2 review')


def capture(state,scan,ledger,archive,cache,reviews,source_commit,archive_commit,now):
    validate(state)
    if not isinstance(reviews,dict) or reviews.get('protocol')!=PROTOCOL or not isinstance(reviews.get('reviews'),dict):
        raise ValueError('Invalid D2 review registry; never reset')
    fresh=ldem_shadow.empty_state()
    diagnostics=ldem_shadow.capture(fresh,scan,ledger,archive,cache,{'reviews':{}},source_commit,archive_commit,now)
    queue={m:[] for m in METHODS};new=0;coverage=0
    scan_at=timestamp(scan.get('generated_at'));hist_at=timestamp(scan.get('history_generated_at'))
    is_fresh=bool(scan_at and hist_at and hist_at.date()==now.date() and hist_at<=scan_at<=now and now-scan_at<=shadow.MAX_SCAN_AGE)
    for row in fresh['observations'].values():
        route=review_scope(row['research_identity'],now.date().isoformat())
        if route is None:continue
        kick=timestamp(row['kickoff_datetime_utc']);hist=timestamp(row['history_generated_at'])
        if not is_fresh or not now<kick<now+timedelta(days=7) or hist.date()!=now.date():continue
        coverage+=1
        for method,side in factual_candidates(row):
            ident=key(row,method,side)
            if ident in state['observations']:continue
            c=context(row,method,side,reviews['reviews'].get(ident),now) if route=='existing_protocol' and kick.date()==now.date() and now>=START else None
            if c:
                state['observations'][ident]={'source':row,'method':method,'side':side,'context':c};new+=1
            else:
                queue[method].append({k:row[k] for k in ('match_id','league','home_team','away_team','kickoff_datetime_utc','research_identity','source_commit','archive_commit','history_generated_at','checklist')} | {'review_key':ident,'method':method,'side':side,'status':'needs_context_and_recheck' if route=='existing_protocol' else 'documentary_only_pending_top_dossier',
                    'scope':route, 'current_rule_constraints':target_constraints(row['research_identity'],side,now.date().isoformat())})
    validate(state)
    return {'new':new,'coverage':coverage,'status':'fresh' if is_fresh and fresh['observations'] else 'unavailable','scan_generated_at':scan.get('generated_at'),'history_generated_at':scan.get('history_generated_at'),'queue':{k:sorted(v,key=lambda x:(x['kickoff_datetime_utc'],x['match_id'],x['side'])) for k,v in queue.items()},'source_diagnostics':diagnostics}


def final_score(row,refs,now,admitted):
    kick=timestamp(row['kickoff_datetime_utc']);related=refs[(row['match_id'],'BTTS')]
    if now<=kick:return None
    if any(timestamp(r.get('kickoff_datetime_utc')) not in (None,kick) for r in related):return None
    scores={f[0] for r in related if timestamp(r.get('kickoff_datetime_utc'))==kick and (f:=_facts(r,'BTTS')) is not None and max(kick,admitted)<f[2]<=now}
    return next(iter(scores)) if len(scores)==1 else None


def report(state,ledger,now,diagnostics):
    validate(state); refs=shadow.references(ledger);rows=[]
    for item in state['observations'].values():
        row=item['source'];c=item['context'];method=item['method'];side=item['side']
        score=final_score(row,refs,now,timestamp(c['admitted_at']))
        outcome=None if score is None else (score[0]>0 and score[1]>0 if method=='ldem' else score[0 if side=='home' else 1]>0)
        rows.append({k:row[k] for k in ('match_id','league','home_team','away_team','kickoff_datetime_utc','research_identity')} | {'method':method,'side':side,'target_level':c['target_level'],'opponent_level':c['opponent_level'],'admitted_at':c['admitted_at'],'outcome':outcome,'final_score':list(score) if score is not None else None})
    def stats(subset):return dict(basic_stats([r for r in subset if r['outcome'] is not None]),total=len(subset),pending=sum(r['outcome'] is None for r in subset))
    result={}
    for m in METHODS:
        subset=[r for r in rows if r['method']==m]
        result[m]={'strict':stats(subset),'by_league':{code:stats([r for r in subset if r['research_identity']['league_id']==lid]) for lid,code in REVIEW_D2.items()},'rows':sorted(subset,key=lambda r:r['kickoff_datetime_utc'])}
    return {'protocol':PROTOCOL,'updated_at':now.isoformat(),'production_selections':0,'review_queue':diagnostics,'methods':result,
            'scope_by_league':{code:('existing_protocol' if lid in D2_LEAGUES else 'documentary_only') for lid,code in REVIEW_D2.items()},
            'notes':['Approved promotion classification; independent D2 cohorts only. No proxy is admitted as evidence.','Coverage requires verified shared scanner history; a missing case is not a failure. No odds or ROI.']}


def main():
    p=argparse.ArgumentParser()
    for name in ('scan','ledger','archive','cache','state','reviews','report'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--source-commit',required=True);p.add_argument('--archive-commit',required=True);a=p.parse_args()
    scan,ledger,archive,cache=[json.loads(path.read_text()) for path in (a.scan,a.ledger,a.archive,a.cache)]
    # Only bootstrap a brand-new pair of state/report files. A missing file after
    # initialisation is a blocker instead of silently resetting observations.
    if a.state.exists()!=a.report.exists():raise ValueError('D2 state/report pair incomplete')
    state=json.loads(a.state.read_text()) if a.state.exists() else empty_state()
    reviews=json.loads(a.reviews.read_text()) if a.reviews.exists() else empty_reviews()
    if a.state.exists() and not a.reviews.exists():raise ValueError('Missing D2 review registry')
    now=datetime.now(timezone.utc);d=capture(state,scan,ledger,archive,cache,reviews,a.source_commit,a.archive_commit,now);r=report(state,ledger,now,d)
    if not a.reviews.exists():a.reviews.write_text(json.dumps(reviews,ensure_ascii=False,indent=2)+'\n')
    a.state.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n');a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({m:{'worklist':len(d['queue'][m]),'strict':r['methods'][m]['strict']} for m in METHODS}))

if __name__=='__main__':main()

