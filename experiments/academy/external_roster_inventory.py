"""Public documentary rosters for leagues without usable provider rosters.

These are a separate inventory. No provider IDs, classifications, live
standings, complete finals inference or production admission are generated.
"""
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse
from . import calendar_d1_documentary as calendar, regional_d1_documentary as regional, season_market_evidence

ARCHIVE = 'docs/external-d1-rosters-2026-12-30.json'
REVIEW_DATE = '2026-12-30'
CONTRACTS = {
    'CY': ('2026/2027',14,'official_federation','cfa.com.cy'),
    'WA': ('2026/2027',16,'official_federation','faw.cymru'),
    'MA': ('2026/2027',16,'official_league','www.lnfp.ma'),
    'DZ': ('2026/2027',16,'secondary_table','www.afrik-foot.com'),
    'JP': ('2026/2027',20,'official_league','www.jleague.jp'),
    'BR': ('2027',20,'official_federation','www.cbf.com.br'),
    'AR': ('2027',30,'official_league','www.ligaprofesional.ar'),
    'NO': ('2027',16,'official_club_calendar','www.godset.no'),
}

def _day(value):
    return date.fromisoformat(value).isoformat()==value

def _source(url, host):
    p=urlparse(url)
    return p.scheme=='https' and p.hostname==host and not p.username and not p.password

def summarize(root, scope, observed_leagues, cutoff):
    result=dict(mode='documentary_only',archive=ARCHIVE,review_date=REVIEW_DATE,
                leagues=[],documented_clubs=0,official_source_clubs=0,
                secondary_source_clubs=0,clubs_with_five_archived_d1_seasons=0,
                clubs_with_five_comparable_market_seasons=0, production_activation=False)
    try:
        if not _day(cutoff) or cutoff<REVIEW_DATE:
            return result
        reg=json.loads((root/ARCHIVE).read_text())
        if (reg['schema'],reg['mode'],reg['review_date'],reg['production_activation']) != (
                'academy-external-roster-inventory-v1','documentary_only',REVIEW_DATE,False):
            return result
        if Counter(l['country'] for l in reg['leagues']) != Counter(CONTRACTS.keys()):
            return result
    except (OSError,ValueError,TypeError,KeyError):
        return result
    scope_counts=Counter((r['country'],r['division']) for r in scope['rows'])
    allowed={(r['country'],r['division']) for r in scope['rows']
             if r['status']!='excluded_by_user' and scope_counts[r['country'],r['division']]==1}
    observed={(l['country'],l['division']) for l in observed_leagues
              if l['status']=='observed_cache_roster'}
    try:
        market_tables=season_market_evidence.load(root)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        market_tables=[]
    for l in reg['leagues']:
        try:
            country=l['country']
            if (country,1) not in allowed or (country,1) in observed:
                continue
            season,n,kind,host=CONTRACTS[country]
            if ((l['season'],len(l['clubs']),l['source_kind'],l['division'])!=(season,n,kind,1)
                    or not _source(l['source_url'],host)
                    or l['source_date'] is not None and
                    (not _day(l['source_date']) or l['source_date']>REVIEW_DATE)):
                continue
            # Reuse and validate existing tables; do not duplicate or guess years.
            mod=calendar if country in calendar.FILES else regional
            filename=mod.FILES[country]+'_d1_sporting_history.json'
            history=json.loads((root/'experiments'/'academy'/filename).read_text())
            mod.summarize(history)
            years=[t['season_start'] for t in history['seasons']]
            historical={r['club'] for t in history['seasons'] for r in t['rows']}
            names=[r['source_name'] for r in l['clubs']]
            bound=[r['historical_club'] for r in l['clubs'] if r['historical_club'] is not None]
            if (any(not isinstance(s,str) or not s.strip() or s!=s.strip() for s in names)
                    or len({s.casefold() for s in names})!=n
                    or len(bound)!=len(set(bound)) or not set(bound)<=historical):
                continue
            records=[]
            for row in l['clubs']:
                club=row['historical_club']
                ranks=[dict(season_start=t['season_start'],rank=r['rank'],stage=t['stage'],
                            source_url=t['source_url']) for t in history['seasons'] for r in t['rows']
                       if club is not None and r['club']==club]
                market=season_market_evidence.for_club(market_tables,country,1,[club],years,cutoff) if club else []
                comparable_years=sorted({m['season_start'] for m in market if m['historical_roster_matches_archive']})
                records.append(dict(season_market_comparisons=market,comparable_market_years=comparable_years,
                    missing_comparable_market_years=sorted(set(years)-set(comparable_years)),source_name=row['source_name'],historical_club=club,
                    archived_d1_ranks=ranks,missing_archived_d1_years=sorted(set(years)-{x['season_start'] for x in ranks}),
                    provider_binding=None,classification=None,match_admission=False))
            result['leagues'].append(dict(country=country,division=1,season=season,source_url=l['source_url'],
                source_kind=kind,source_date=l['source_date'],documented_clubs=n,
                official_source=kind!='secondary_table',
                historical_archive=filename,expected_historical_years=years,
                clubs_with_five_archived_d1_seasons=sum(len(r['archived_d1_ranks'])==5 for r in records),
                clubs_with_five_comparable_market_seasons=sum(len(r['comparable_market_years'])==5 for r in records),
                status='provider_binding_required',clubs=records,production_activation=False,
                identity_hold_note=l.get('identity_hold_note')))
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            continue
    result['documented_clubs']=sum(l['documented_clubs'] for l in result['leagues'])
    result['official_source_clubs']=sum(l['documented_clubs'] for l in result['leagues'] if l['official_source'])
    result['secondary_source_clubs']=result['documented_clubs']-result['official_source_clubs']
    result['clubs_with_five_archived_d1_seasons']=sum(l['clubs_with_five_archived_d1_seasons'] for l in result['leagues'])
    result['clubs_with_five_comparable_market_seasons']=sum(l['clubs_with_five_comparable_market_seasons'] for l in result['leagues'])
    return result
