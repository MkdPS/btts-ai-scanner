"""Academy corrected +0.5 D1, separate prospective registry from legacy A-1.

Uses the approved protocol's evidence and factual criteria, never reclassifies
historical or legacy results. For unmapped leagues the independent reviewer
must explicitly verify that the fixture is first-division championship football.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse,json
from app.prospective_audit import timestamp
from experiments.model_validation import ldem_shadow, shadow
from experiments.model_validation.ldem_research import basic_stats
from experiments.team_goal_a.backtest import Match
from .protocol import classify, claim, evidence_ok, LEVELS
from .d1_scope import review_scope as d1_review_scope
from .priority_d1 import fixture_dossier
from app.team_goal_evidence import DIVISIONS
from .structural_evidence import load_registry, fixture_hold, scope_pending, negative_top_evidence
from .d2_prospective import factual_candidates, final_score, TOP_CONTEXT, key

PROTOCOL='academy-team-goal-prospective-v2'
START=datetime(2026,12,20,21,30,tzinfo=timezone.utc)
METHOD='team_goal'


def empty():return {'protocol':PROTOCOL,'observations':{}}


def context(row,side,review,now):
    if not isinstance(review,dict) or (METHOD,side) not in factual_candidates(row):return None
    ident=row['research_identity'];kick=timestamp(row['kickoff_datetime_utc']);checked=timestamp(review.get('reviewed_at'))
    if (scope_pending(ident) or not checked or not kick or not checked<=now<kick-timedelta(minutes=10)
        or checked.date()!=kick.date() or now.date()!=kick.date()
        or review.get('protocol')!=PROTOCOL or review.get('method')!=METHOD or review.get('side')!=side
        or review.get('match_id')!=row['match_id'] or review.get('research_identity')!=ident
        or timestamp(review.get('kickoff_datetime_utc'))!=kick or review.get('checklist')!=row['checklist']
        or not isinstance(review.get('seasonal'),list) or not isinstance(review.get('claims'),list)):
        return None
    try:year=int(ident['season'].split('/')[0])
    except (TypeError,ValueError,KeyError):return None
    day=kick.date().isoformat();lid=ident['league_id'];home=ident['home_team_id'];away=ident['away_team_id'];t,o=(home,away) if side=='home' else (away,home)
    levels={team:classify(review['seasonal'],team,lid,year,day) for team in (t,o)}
    if levels[t] not in LEVELS[:4 if side=='home' else 2] or levels[o] not in LEVELS:return None
    fixture_check=review.get('fixture_evidence')
    if (not evidence_ok(fixture_check,day) or fixture_check.get('confirmed') is not True
        or type(fixture_check.get('division')) is not int or fixture_check['division']!=1
        or fixture_check.get('competition_type')!='league'
        or timestamp(fixture_check.get('kickoff_datetime_utc'))!=kick or fixture_check.get('research_identity')!=ident):return None
    fixture=Match(day,home,away,(0,0),None)
    for criterion in TOP_CONTEXT:
        if claim(review['claims'],fixture,lid,t,criterion) is not True:return None
    stake=next(r for r in review['claims'] if isinstance(r,dict) and (r.get('league'),r.get('day'),r.get('home'),r.get('away'),r.get('team'),r.get('criterion'))==(lid,day,home,away,t,'stake'))
    if stake.get('kind') not in ('title','champions_league','europa','conference','survival'):return None
    return {'admitted_at':now.isoformat(),'target_level':levels[t],'opponent_level':levels[o],'review':review}


def validate(state):
    if not isinstance(state,dict) or state.get('protocol')!=PROTOCOL or not isinstance(state.get('observations'),dict):raise ValueError('Invalid TOP v2 state; never reset')
    for k,item in state['observations'].items():
        row=item['source'];side=item['side'];c=item['context']
        ldem_shadow.validate_state({'protocol':ldem_shadow.PROTOCOL,'observations':{shadow.state_key(row['match_id'],'BTTS'):row}})
        kick=timestamp(row['kickoff_datetime_utc']);cap=timestamp(row['captured_at']);at=timestamp(c['admitted_at']);hist=timestamp(row['history_generated_at'])
        if (k!=key(row,METHOD,side) or cap<START or not cap<=at<kick or not hist.date()==cap.date()==kick.date()
            or row.get('context') is not None or context(row,side,c['review'],at)!=c):raise ValueError('Invalid frozen TOP v2 review')


def capture(state,scan,ledger,archive,cache,reviews,source_commit,archive_commit,now):
    validate(state)
    if not isinstance(reviews,dict) or reviews.get('protocol')!=PROTOCOL or not isinstance(reviews.get('reviews'),dict):raise ValueError('Invalid TOP v2 reviews')
    fresh=ldem_shadow.empty_state()
    diagnostics=ldem_shadow.capture(fresh,scan,ledger,archive,cache,{'reviews':{}},source_commit,archive_commit,now)
    scan_at=timestamp(scan.get('generated_at'));hist_at=timestamp(scan.get('history_generated_at'))
    is_fresh=bool(scan_at and hist_at and hist_at.date()==now.date() and hist_at<=scan_at<=now and now-scan_at<=shadow.MAX_SCAN_AGE)
    queue=[];holds=[];coverage=0;new=0;registry=load_registry()
    for row in fresh['observations'].values():
        ident=row['research_identity'];kick=timestamp(row['kickoff_datetime_utc']);hist=timestamp(row['history_generated_at'])
        if scope_pending(ident) or not is_fresh or not now<kick<now+timedelta(days=7) or hist.date()!=now.date():continue
        d1_scope=d1_review_scope(ident,now.date().isoformat())
        if d1_scope and d1_scope['status']!='documentary_only':continue
        coverage+=1
        hold=fixture_hold(row,registry,now)
        for method,side in factual_candidates(row):
            if method!=METHOD:continue
            k=key(row,METHOD,side)
            if k in state['observations']:continue
            dossier={k:row[k] for k in ('match_id','league','home_team','away_team','kickoff_datetime_utc','research_identity','source_commit','archive_commit','history_generated_at','checklist')} | {'review_key':k,'method':METHOD,'side':side,'status':'needs_context_and_recheck','division_status':'mapped_d1' if ident['league_id'] in DIVISIONS else 'requires_official_d1_verification'}
            if d1_scope:
                dossier.update(status='documentary_only_pending_top_dossier',division_status='mapped_d1_documentary_only',d1_documentary_scope=d1_scope)
                detail=fixture_dossier(ident,now.date().isoformat(),"team_goal")
                if detail is not None:
                    dossier["priority_structural_dossier"]=detail
                    if side=="away":
                        negative=negative_top_evidence(ident,registry,now.date().isoformat())
                        if negative:
                            dossier.update(status="documented_non_top12",structural_evidence=negative)
            if hold:
                holds.append(dossier|{'status':'official_fixture_hold','fixture_evidence':hold});continue
            c=context(row,side,reviews['reviews'].get(k),now) if kick.date()==now.date() and now>=START and not d1_scope else None
            if c:
                state['observations'][k]={'source':row,'side':side,'context':c};new+=1
            else:queue.append(dossier)
    validate(state)
    return {'new':new,'coverage':coverage,'status':'fresh' if is_fresh and fresh['observations'] else 'unavailable','scan_generated_at':scan.get('generated_at'),'history_generated_at':scan.get('history_generated_at'),'rows':sorted(queue,key=lambda r:(r['kickoff_datetime_utc'],r['match_id'],r['side'])),'fixture_holds':holds,'source_diagnostics':diagnostics}


def report(state,ledger,now,diagnostics):
    validate(state);refs=shadow.references(ledger);rows=[]
    for item in state['observations'].values():
        row=item['source'];side=item['side'];c=item['context'];score=final_score(row,refs,now,timestamp(c['admitted_at']))
        outcome=None if score is None else score[0 if side=='home' else 1]>0
        rows.append({k:row[k] for k in ('match_id','league','home_team','away_team','kickoff_datetime_utc','research_identity')} | {'method':METHOD,'side':side,'target_level':c['target_level'],'opponent_level':c['opponent_level'],'admitted_at':c['admitted_at'],'outcome':outcome,'final_score':list(score) if score is not None else None})
    def stats(subset):return dict(basic_stats([r for r in subset if r['outcome'] is not None]),total=len(subset),pending=sum(r['outcome'] is None for r in subset))
    return {'protocol':PROTOCOL,'updated_at':now.isoformat(),'production_selections':0,'review_queue':diagnostics,'strict':stats(rows),'by_league':{l:stats([r for r in rows if r['research_identity']['league_id']==l]) for l in sorted({r['research_identity']['league_id'] for r in rows})},'rows':sorted(rows,key=lambda r:r['kickoff_datetime_utc']),'notes':['Nouvelle cohorte Academy +0,5 D1, distincte de A-1/TOP4 et D2; aucun rattrapage historique.','Le calendrier doit prouver la D1, les cinq saisons et les quatre critères qualitatifs restent obligatoires. Aucun proxy ou résultat de production.']}


def main():
    p=argparse.ArgumentParser()
    for name in ('scan','ledger','archive','cache','state','reviews','report'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--source-commit',required=True);p.add_argument('--archive-commit',required=True);a=p.parse_args()
    scan,ledger,archive,cache=[json.loads(path.read_text()) for path in (a.scan,a.ledger,a.archive,a.cache)]
    if a.state.exists()!=a.report.exists():raise ValueError('TOP v2 state/report pair incomplete')
    state=json.loads(a.state.read_text()) if a.state.exists() else empty()
    if a.state.exists() and not a.reviews.exists():raise ValueError('Missing TOP v2 reviews')
    reviews=json.loads(a.reviews.read_text()) if a.reviews.exists() else {'protocol':PROTOCOL,'reviews':{}}
    now=datetime.now(timezone.utc);d=capture(state,scan,ledger,archive,cache,reviews,a.source_commit,a.archive_commit,now);r=report(state,ledger,now,d)
    if not a.reviews.exists():a.reviews.write_text(json.dumps(reviews,ensure_ascii=False,indent=2)+'\n')
    a.state.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n');a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'worklist':len(d['rows']),'strict':r['strict']}))

if __name__=='__main__':main()

