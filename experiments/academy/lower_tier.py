"""Independent lower-tier descriptive replay, no live or strict promotion.

Fact-only cohorts use all complete D2 schedules. The separately labelled
promotion proxy is deliberately limited to England and Germany where the
historical playoff boundaries for the tested seasons are documented. Exact
identity, complete previous seasons, same-day withholding, and unambiguous
point ranks are required. No manual evidence or final-season rank leakage.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse,json
from experiments.team_goal_a.backtest import DIVISIONS,read_season,table,ranges
from experiments.team_goal_a.context_audit import measurement
from .protocol import ldem_facts,status

SCHEMA='academy-lower-tier-research-v1'
RULES={
 'en.2':dict(playoff=6,source='https://www.efl.com/news/2026/may/04/everything-you-need-to-know-ahead-of-the-efl-play-offs/',
             current_change='https://www.efl.com/news/2026/march/05/efl-statement--sky-bet-championship-play-off-format/'),
 'de.2':dict(playoff=3,source='https://www.bundesliga.com/en/faq/what-are-the-rules-and-regulations-of-soccer/how-does-promotion-and-relegation-work-in-the-bundesliga-10645'),
}

def expected_size(d,y):
    if d=='en.2':return 24
    if d=='de.2':return 18
    if d=='es.2':return 22
    if d=='it.2':return 22 if y<2018 else 19 if y==2018 else 20
    if d=='fr.2':return 20 if y<2024 else 18
    raise ValueError('unsupported division')


def promotion_proxy(team,division,year,first_day,schedules,tables):
    """4/5 same/higher-tier promotion-zone proxy; not actual ambitions or TOP."""
    if division not in RULES:return None
    strong=[]
    cutoff=RULES[division]['playoff']; d1=division.replace('.2','.1')
    for y in range(year-5,year):
        g1,g2=schedules.get((d1,y)),schedules.get((division,y))
        if not g1 or not g2 or max(g1[-1].day,g2[-1].day)>=first_day:return None
        p1,p2=tables[d1,y],tables[division,y]
        if team in p1 and team in p2:return None
        if team in p1:strong.append(True)
        elif team in p2:
            lo,hi=ranges(p2,team)
            if lo<=cutoff<hi:return None # an official tie-break is not reconstructed
            strong.append(hi<=cutoff)
        else:return None
    if sum(strong)>=4:return 'promotion_proxy'
    if strong.count(False)>=4:return 'lower_proxy'
    return 'mixed'


def stake_proxy(points,played,team,n,playoff):
    """Descriptive proximity to promotion boundaries, not true sporting stake."""
    if len(points)!=n or played[team]<n-1 or min(played.values())<n-2:return False
    p=points[team];order=sorted(points.values(),reverse=True)
    return any(abs(p-order[k-1])<=3 for k in (2,playoff))


def summarize(rows):
    complete=[r for r in rows if r['complete']]
    return {'all_matches':measurement(rows),'complete_window':measurement(complete),
            'factual':measurement([r for r in complete if r['fact_pass']]),
            'factual_with_known_proxy_levels':measurement([r for r in complete if r['fact_pass'] and r['proxy_evaluable']]),
            'factual_plus_promotion_proxy':measurement([r for r in complete if r['fact_pass'] and r['proxy_disparity']]),
            'factual_plus_proxy_stake':measurement([r for r in complete if r['fact_pass'] and r['proxy_disparity'] and r['proxy_stake']])}


def summarize_top(rows):
    return {'opposite_venue_after_win':measurement([r for r in rows if r['opposite'] and not r['setback']]),
            'opposite_venue_after_setback':measurement([r for r in rows if r['opposite'] and r['setback']]),
            'known_proxy_levels_after_setback':measurement([r for r in rows if r['opposite'] and r['setback'] and r['proxy_evaluable']]),
            'promotion_proxy_after_setback':measurement([r for r in rows if r['opposite'] and r['setback'] and r['proxy_disparity']]),
            'promotion_proxy_stake_after_setback':measurement([r for r in rows if r['opposite'] and r['setback'] and r['proxy_disparity'] and r['proxy_stake']])}


def report(folder,first=2016,last=2024):
    schedules={};tables={};coverage=[];windows=[];ldem=[];top=[]
    divisions=[d.replace('.1','.2') for d in DIVISIONS]
    for d in (*DIVISIONS,*divisions):
        for y in range(first,last+1):
            games,meta=read_season(folder,y,d)
            if games and d.endswith('.2') and meta['teams']!=expected_size(d,y):
                games=None;meta=dict(meta,status='excluded',reason='unexpected D2 league size')
            schedules[d,y]=games
            if games:tables[d,y]=table(games)[0]
            coverage.append(meta)
    for d in divisions:
        for year in range(first,last+1):
            games=schedules[d,year]
            if not games:
                windows.append(dict(league=d,season=year,status='excluded_or_unavailable'));continue
            clubs=sorted(tables[d,year]);n=len(clubs)
            levels={team:promotion_proxy(team,d,year,games[0].day,schedules,tables) for team in clubs}
            pts=Counter({t:0 for t in clubs});played=Counter({t:0 for t in clubs});past=defaultdict(list);days=defaultdict(list)
            for m in games:days[m.day].append(m)
            for day,batch in sorted(days.items()):
                for m in batch:
                    h,a=m.home,m.away
                    flags,_=ldem_facts(m,past[h],past[a])
                    def disparity(t,o):return levels[t]=='promotion_proxy' and levels[o]=='lower_proxy'
                    def stakes(t):return d in RULES and stake_proxy(pts,played,t,n,RULES[d]['playoff'])
                    ldem.append(dict(league=d,season=year,won=m.ft[0]>0 and m.ft[1]>0,
                        complete=all(v is not None for v in flags.values()),fact_pass=status(flags)=='passed',
                        proxy_evaluable=levels[a] is not None and levels[h] is not None,
                        proxy_disparity=disparity(a,h),proxy_stake=stakes(a)))
                    for t,o in ((h,a),(a,h)):
                        if not past[t]:continue
                        prev=past[t][-1]
                        top.append(dict(league=d,season=year,won=m.goals(t)>0,first_half=m.first_half(t),
                            opposite=prev.side(t)!=m.side(t),setback=prev.points(t)<3,
                            proxy_evaluable=levels[t] is not None and levels[o] is not None,
                            proxy_disparity=disparity(t,o),proxy_stake=stakes(t)))
                for m in batch:
                    for t in (m.home,m.away):past[t].append(m);pts[t]+=m.points(t);played[t]+=1
            windows.append(dict(league=d,season=year,status='audited',matches=len(games),teams=n,
                 known_promotion_proxy_teams=sum(v is not None for v in levels.values())))
    return dict(schema=SCHEMA,mode='descriptive_only',production_selections=0,strict_selections=0,
                coverage=coverage,windows=windows,rules=RULES,ldem=summarize(ldem),team_goal=summarize_top(top),
                by_league={d:dict(ldem=summarize([r for r in ldem if r['league']==d]),
                                   team_goal=summarize_top([r for r in top if r['league']==d])) for d in divisions},
                limitations=['Fact-only criteria do not establish an Academy selection.',
                  'Promotion proxy: at least four of five completed seasons in D1 or D2 promotion zone; weaker proxy: four of five out of D2 promotion zone. Exact team spelling; no inference for missing seasons, third tiers, ambiguous ties or sanctions.',
                  'England and Germany only for promotion proxy; historical six/three boundaries. Current 2026/27 Championship playoff expansion not applied retroactively.',
                  'Proximity within three points of automatic/playoff boundary in second half is exploratory, not proof of actual stakes or historical budget/ambitions.',
                  'No odds, calibration, ROI or independent prospective validation. No changes to strict D1 cohorts.'])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--sources',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.write_text(json.dumps(report(a.sources),ensure_ascii=False,indent=2)+'\n')
