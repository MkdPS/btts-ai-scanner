"""Read-only comparison of explicitly mapped manual picks against a V3 snapshot.

Input is a private JSON list; never commit personal bet records. The comparator
uses exact provider identity, kickoff, method and side, never fuzzy club names.
It neither admits selections nor infers rejection from an absent trace.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from app.prospective_audit import timestamp
from .factual_gate_audit import IDENTITY

VARIANTS = {('team_goal', 'home'), ('team_goal', 'away'), ('ldem', 'away')}


def fixture_key(row):
    if not isinstance(row, dict):
        return None
    identity = row.get('research_identity')
    mid = row.get('match_id')
    kick = timestamp(row.get('kickoff_datetime_utc'))
    if (not isinstance(mid, str) or not mid or not kick or not isinstance(identity, dict)
            or any(not isinstance(identity.get(k), str) or not identity[k] for k in IDENTITY)
            or identity['home_team_id'] == identity['away_team_id']):
        return None
    return (mid, kick, *(identity[k] for k in IDENTITY))


def pick_key(row):
    fixture = fixture_key(row)
    if fixture is None:
        return None
    method, side = row.get('method'), row.get('side')
    if not isinstance(method, str) or not isinstance(side, str) or (method, side) not in VARIANTS:
        return None
    return (*fixture, method, side)


def compare(manual, work):
    if not isinstance(manual, list):
        raise ValueError('Manual input must be a list of explicitly mapped picks')
    audit = work.get('factual_audit') or {}
    traced = work.get('status') == 'fresh' and audit.get('schema') == 'academy-v3-factual-audit-v1'
    traces, candidates = defaultdict(list), defaultdict(list)
    if traced:
        for row in audit.get('fixtures', []):
            if (k := fixture_key(row)) is not None:
                traces[k[0]].append(row)
    if work.get('status') == 'fresh':
        for row in work.get('rows', []):
            if (k := pick_key(row)) is not None:
                candidates[(k[0], k[-2], k[-1])].append(row)
    seen = set()
    results = []
    for i, row in enumerate(manual):
        k = pick_key(row)
        item = {'input_index': i, 'status': 'invalid_or_unmapped', 'admission_use': False}
        if k is None:
            results.append(item)
            continue
        item.update(match_id=k[0], method=k[-2], side=k[-1])
        if k in seen:
            item['status'] = 'duplicate_manual_pick'
            results.append(item)
            continue
        seen.add(k)
        if work.get('status') != 'fresh':
            item['status'] = 'snapshot_unavailable'
        else:
            fixtures = traces.get(k[0], [])
            rows = candidates.get((k[0], k[-2], k[-1]), [])
            if (len(fixtures) > 1 or len(rows) > 1 or
                    any(fixture_key(f) != k[:-2] for f in fixtures) or any(pick_key(r) != k for r in rows)):
                item['status'] = 'ambiguous_or_mismatched_identity'
            elif rows:
                item.update(status='factual_pass_context_review', missing=rows[0].get('missing'),
                            structural_status=rows[0].get('structural_status'),
                            history_refresh_required=rows[0].get('history_refresh_required'))
            elif not traced:
                item['status'] = 'trace_unavailable'
            elif not fixtures:
                item['status'] = 'not_traced_in_snapshot'
            elif fixtures[0].get('status') != 'evaluated':
                item.update(status='fixture_gate', fixture_status=fixtures[0].get('status'))
            else:
                variants = [v for v in fixtures[0].get('variants', [])
                            if (v.get('method'), v.get('side')) == k[-2:]]
                if len(variants) == 1 and variants[0].get('factual_status') in ('failed', 'unknown'):
                    v = variants[0]
                    item.update(status='factual_'+v['factual_status'], failed=v.get('failed', []),
                                unknown=v.get('unknown', []))
                else:
                    item['status'] = 'inconsistent_or_missing_variant'
        results.append(item)
    return {'snapshot_at': work.get('updated_at'), 'source_commit': work.get('source_commit'),
            'admission_use': False, 'counts': dict(Counter(r['status'] for r in results)), 'rows': results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manual', type=Path, required=True)
    p.add_argument('--worklist', type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(compare(json.loads(args.manual.read_text()), json.loads(args.worklist.read_text())),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
