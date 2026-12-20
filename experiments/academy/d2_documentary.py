"""Read-only evidence inventory, never accepted as a strict review.

Five season membership/results can be sourced without proving TOP equivalence.
The frozen queue is documentary intake, not a live forecast or result ledger.
"""
from collections import Counter
from datetime import date, datetime
import json
from pathlib import Path
from urllib.parse import urlparse
from .promotion import D2_LEAGUES
from .d2_prospective import factual_candidates

REGISTRY = Path(__file__).with_name('d2_documentary_registry.json')
SCHEMA = 'academy-d2-documentary-inventory-v1'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def source_ok(value):
    parsed = urlparse(value or '')
    return parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username


def instant(value):
    d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(d.utcoffset() is not None, 'timezone required')
    return d


def validate(reg):
    require(reg['schema']==SCHEMA and reg['mode']=='documentary_only' and reg['production_selections']==0, 'not a documentary inventory')
    day = date.fromisoformat(reg['review_date'])
    scan, report = map(instant, (reg['source_scan_generated_at'],reg['source_report_updated_at']))
    require(scan <= report and report.date() <= day, 'future or inconsistent snapshot')
    clubs = {}
    for c in reg['clubs']:
        tid = c['team_id']
        require(tid not in clubs and c['league_id'] in D2_LEAGUES and c['structural_level'] is None, 'duplicate, out of scope or inferred class')
        rows = c['seasons']
        require([r['season'] for r in rows] == list(range(day.year-5,day.year)), 'five completed seasons required')
        for r in rows:
            require(type(r['division']) is int and r['division']>0 and type(r['points']) is int, 'invalid historical numbers')
            require((type(r['rank']) is int and r['rank']>0) or (r['rank'] is None and r.get('uncertainty')), 'rank missing without reason')
            require(source_ok(r['source_url']) and r['source_type'] in ('official','historical_secondary'), 'invalid source')
        for category in ('finance','ambition','other_evidence'):
            for e in c[category]:
                require(source_ok(e['source_url']), 'source missing')
                if 'published_date' in e:
                    require(date.fromisoformat(e['published_date'])<=day, 'future evidence')
                if 'published_month' in e:
                    require(date.fromisoformat(e['published_month']+'-01')<=day, 'future month')
                if category=='finance':
                    require(date.fromisoformat(e['period_end'])<=day and type(e['amount']) is int and e['amount']>=0 and e['scope'] and e['metric'] and e['currency'], 'financial definition missing')
        clubs[tid]=c
    seen=set(); matches={}
    for r in reg['fixtures']:
        ident=r['research_identity'];mid=r['match_id']; method=r['method']; side=r['side']; k=r['review_key']
        require(k==json.dumps([mid,method,side],separators=(',',':')) and k not in seen and r['strict_review'] is False, 'invalid or duplicate review key')
        require(instant(r['kickoff_datetime_utc'])>report, 'not a pre-match snapshot')
        require(ident['season']==f'{day.year}/{day.year+1}' and ident['home_team_id']!=ident['away_team_id'], 'invalid team identity')
        for venue in ('home','away'):
            c=clubs[ident[venue+'_team_id']]
            require(c['league_id']==ident['league_id'] and c['name']==r[venue+'_team'], 'club identity mismatch')
        require((method,side) in factual_candidates(r), 'factual checklist mismatch')
        cal=r['calendar'];status=cal['status']
        require(status in ('official_dated','official_dynamic','official_date_only','not_verified'), 'invalid calendar status')
        if status!='not_verified':require(source_ok(cal['source_url']), 'calendar source missing')
        if status=='official_dated':require(date.fromisoformat(cal['published_date'])<=day, 'calendar dated after review')
        sig=(ident,r['kickoff_datetime_utc'],cal)
        require(mid not in matches or matches[mid]==sig, 'conflicting fixture identity or calendar')
        matches[mid]=sig;seen.add(k)
    return clubs,matches


def summarize(reg):
    clubs,matches=validate(reg)
    n=len(clubs); rows=[r for c in clubs.values() for r in c['seasons']]
    counts=Counter(r['method'] for r in reg['fixtures'])
    return dict(schema=SCHEMA,mode=reg['mode'],review_date=reg['review_date'],
        source_report_updated_at=reg['source_report_updated_at'],clubs=n,season_records=len(rows),
        ranks_documented=sum(r['rank'] is not None for r in rows),official_season_sources=sum(r['source_type']=='official' for r in rows),
        clubs_with_partial_finance=sum(bool(c['finance']) for c in clubs.values()),
        clubs_with_partial_ambition=sum(bool(c['ambition']) for c in clubs.values()),
        strict_classifications=0,fixture_count=len(matches),dossiers=dict(counts),
        calendar_status=dict(Counter(sig[2]['status'] for sig in matches.values())),strict_reviews=0,
        production_selections=0,notes=[reg['note'],'Chaque dossier reste incomplet: équivalences saisonnières, budgets et ambitions actuels, disparité réelle, enjeu et conséquence, capacités et comportements à prouver. Une page calendrier dynamique ne fournit pas de date de publication. Les checklists devront être recalculées le jour du match.'])


def load_registry():
    reg=json.loads(REGISTRY.read_text(encoding='utf-8'))
    return {'summary':summarize(reg),'inventory':reg}
