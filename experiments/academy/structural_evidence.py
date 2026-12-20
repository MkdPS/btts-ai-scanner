"""Narrow negative structural evidence. Never grants TOP status.

The audited correspondence is for a stable provider league/team identity,
current top-flight season and five completed prior seasons. A lower-division
history can refute recurrent top-flight title/UCL status; it cannot establish
TOP4/maintenance or grant eligibility. Unknown remains unknown.
"""
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

REGISTRY=Path(__file__).with_name('structural_evidence.json')
SCHEMA='academy-structural-evidence-v1'

def source_ok(value):
    try:
        u=urlparse(value)
        return u.scheme=='https' and u.hostname=='www.ligaportugal.pt' and not u.username and not u.password
    except (ValueError,TypeError,AttributeError):
        return False


def load_registry():
    return json.loads(REGISTRY.read_text(encoding='utf-8'))


def negative_top_evidence(identity, registry, cutoff):
    """Return only a sourced contradiction of the away TOP1/2 role, or None."""
    if not isinstance(registry,dict) or registry.get('schema')!=SCHEMA or not isinstance(registry.get('records'),list):
        raise ValueError('Invalid structural evidence registry')
    try:
        year=int(identity['season'].split('/')[0]);day=date.fromisoformat(cutoff)
        matches=[r for r in registry['records'] if (r['league_id'],r['team_id'],r['season_start'])==
                 (identity['league_id'],identity['away_team_id'],year)]
        if len(matches)!=1:return None
        r=matches[0]; seasons=r['records']
        if (r['league_division']!=1 or date.fromisoformat(r['reviewed_date'])>day
            or not source_ok(r.get('binding_source')) or len(seasons)!=5
            or {s['season'] for s in seasons}!=set(range(year-5,year))
            or any(type(s['division']) is not int or s['division']<1 or type(s['rank']) is not int or s['rank']<1
                   or not source_ok(s.get('source_url')) for s in seasons)):
            return None
        lower=sum(s['division']>1 for s in seasons)
        # Two or more completed seasons outside the top flight make 4/5
        # top-flight title/UCL campaigns impossible; never use current ranking.
        if lower<2:return None
        return {'status':'documented_non_top12','club':r['club_name'],'lower_division_seasons':lower,
                'reviewed_date':r['reviewed_date'],'note':r['note'],'seasons':seasons,'binding_source':r['binding_source']}
    except (KeyError,ValueError,TypeError,AttributeError):
        return None
