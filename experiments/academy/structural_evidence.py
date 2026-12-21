"""Sourced contradictions, never positive TOP assignment or automatic truth.

Five complete seasons are needed for positive structural classification. Two
independently documented incompatible seasons within that window suffice to
refute 4/5 eligibility. Exact league/team/season identity is mandatory. A
fixture hold is restricted to the exact provider ID, teams and original time;
it neither changes the production provider nor settles existing measurements.
"""
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse
from app.prospective_audit import timestamp
from app.team_goal_evidence import DIVISIONS
from .d2_scope import DOCUMENTARY_D2, PENDING_D2, DOCUMENTARY

REGISTRY=Path(__file__).with_name('structural_evidence.json')
SCHEMA='academy-structural-evidence-v1'
# Scope the documentary source domains to the specific national competition.
DOMAINS={
 'l_4H43wr':{'eredivisie.nl','keukenkampioendivisie.nl'},
 'l_4QexZg':{'www.ligaportugal.pt'},
 'l_1Kknkl':{'psl.co.za','www.psl.co.za'},
 'l_46aZMC':{'egyptianproleague.com','www.egyptianproleague.com','english.ahram.org.eg'},
 'l_3hW1NO':{'thaileague.co.th','www.rsssf.org'},
 'l_2L6d1F':{'www.proleague.be'},
 'l_4d6Bwl':{'report.sfl.ch','sfl.ch','tv.sfl.ch'},
 'l_1LMdEO':{'spfl.co.uk'},
 'l_49Zmno':{'www.dbu.dk','dbu.dk'},
}
KINDS={
 'l_4H43wr':{'lower_division'},
 'l_4QexZg':{'lower_division'},
 'l_1Kknkl':{'lower_division'},
 'l_46aZMC':{'lower_division','relegation'},
 'l_3hW1NO':{'lower_division'},
 'l_2L6d1F':{'conference_playoffs','lower_division','outside_championship_group'},
 'l_4d6Bwl':{'lower_division','outside_championship_group'},
 'l_1LMdEO':{'bottom_six'},
 'l_49Zmno':{'bottom_six','lower_division'},
}

def source_ok(value,league_id='l_4QexZg'):
    try:
        u=urlparse(value)
        return u.scheme=='https' and u.hostname in DOMAINS.get(league_id,set()) and not u.username and not u.password
    except (ValueError,TypeError,AttributeError):
        return False


def load_registry():
    return json.loads(REGISTRY.read_text(encoding='utf-8'))


def scope_pending(identity):
    """Explicitly mapped lower tiers need a separate promotion-based protocol.
    Never infer a division from the human-readable league label. Other leagues
    remain subject to the existing strict documentary review gate.
    """
    # Saudi First Division is the second tier, despite the provider's label.
    # Exclude it from D1; do not extend the approved five-country D2 cohort.
    if identity.get('league_id')=='l_3CB6qX':
        return {'status':'division_protocol_pending','division':'sa.2',
                'source_url':'https://www.spl.com.sa/en/news/rsl-101-get-to-know-the-saudi-top-flight',
                'published_date':'2024-08-01',
                'note':'Yelo First Division : deuxième niveau saoudien officiel, hors périmètre des cinq D2 approuvées.'}
    # User excluded Turkish D2 from the Academy scope; the cache label 1. Lig has
    # ambiguous country INT. Do not bind it to a D1 or D2 without evidence.
    if identity.get('league_id')=='l_1BFfna':
        return {'status':'division_protocol_pending','division':'unconfirmed',
                'source_url':'https://github.com/MkdPS/btts-ai-scanner/blob/59d5ece77dd0c041c7099cf2ed2db718ea3d11c9/data/history.json',
                'note':'1. Lig : fournisseur pays INT, périmètre non vérifié; D2 turque exclue par décision utilisateur du 21 décembre 2026.'}
    lid=identity.get('league_id')
    if lid in DOCUMENTARY_D2:
        return {'status':'division_protocol_pending','division':DOCUMENTARY_D2[lid],
                'source_url':DOCUMENTARY[lid]['roster_source'],
                'note':'D2 officiellement rapprochée pour 2026/27; revue documentaire distincte, pas de sélection stricte.'}
    if lid in PENDING_D2:
        return {'status':'division_protocol_pending','division':PENDING_D2[lid],
                'note':'Candidat D2; identité complète et règles saisonnières à vérifier avant revue D2.'}
    code=DIVISIONS.get(lid)
    if code and code.split('.')[1]!='1':
        return {'status':'division_protocol_pending','division':code,'note':
                ('Dossier D2 : méthode promotion approuvée, registre prospectif distinct.' if code.endswith('.2') else 'Dossier D3/D4 : hors protocole D1 et D2.')}
    return None


def negative_top_evidence(identity, registry, cutoff):
    if not isinstance(registry,dict) or registry.get('schema')!=SCHEMA or not isinstance(registry.get('records'),list):
        raise ValueError('Invalid structural evidence registry')
    try:
        year=int(identity['season'].split('/')[0]);day=date.fromisoformat(cutoff)
        league=identity['league_id']
        matches=[r for r in registry['records'] if (r['league_id'],r['team_id'],r['season_start'])==
                 (league,identity['away_team_id'],year)]
        if len(matches)!=1:return None
        r=matches[0]
        if (type(r['league_division']) is not int or r['league_division']!=1 or date.fromisoformat(r['reviewed_date'])>day
            or not source_ok(r.get('binding_source'),league)):return None
        # Retain exact five-season checks for the original complete dossier.
        if 'records' in r:
            if 'witnesses' in r:return None
            seasons=r['records']
            if (len(seasons)!=5 or {s['season'] for s in seasons}!=set(range(year-5,year))
                or any(type(s['division']) is not int or s['division']<1 or type(s['rank']) is not int or s['rank']<1
                   or not source_ok(s.get('source_url'),league) for s in seasons)):
                return None
            lower=sum(s['division']>1 for s in seasons);incompatible=lower
            if lower<2:return None
        else:
            seasons=r['witnesses']
            if not isinstance(seasons,list) or not 2<=len(seasons)<=5:return None
            years=[s['season'] for s in seasons]
            if len(set(years))!=len(years) or any(type(y) is not int or y not in range(year-5,year) for y in years):return None
            if any(s['kind'] not in KINDS.get(league,set()) or not source_ok(s.get('source_url'),league)
                   or not isinstance(s.get('reason'),str) or not s['reason'].strip() for s in seasons):return None
            lower=sum(s['kind']=='lower_division' for s in seasons);incompatible=len(seasons)
        return {'status':'documented_non_top12','club':r['club_name'],'lower_division_seasons':lower,
                'incompatible_seasons':incompatible,'reviewed_date':r['reviewed_date'],'note':r['note'],
                'seasons':seasons,'binding_source':r['binding_source']}
    except (KeyError,ValueError,TypeError,AttributeError):
        return None


def fixture_hold(row,registry,now):
    """Manual source-confirmed postponement scoped to the original fixture."""
    try:
        identity=row['research_identity'];kick=timestamp(row['kickoff_datetime_utc'])
        if not kick or not now<kick:return None
        matches=[r for r in registry.get('fixture_holds',[]) if r.get('match_id')==row['match_id']
                 and r.get('research_identity')==identity and timestamp(r.get('kickoff_datetime_utc'))==kick]
        if len(matches)!=1:return None
        r=matches[0]
        if (r.get('status')!='postponed' or date.fromisoformat(r['reviewed_date'])>now.date()
            or not source_ok(r.get('source_url'),identity['league_id']) or not isinstance(r.get('note'),str) or not r['note'].strip()):return None
        return {k:r[k] for k in ('status','reviewed_date','source_url','note')}
    except (KeyError,ValueError,TypeError,AttributeError):
        return None
