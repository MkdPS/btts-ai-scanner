"""Dated public LFP review fallback: reconcile again, never renew the observation.

This path can recover from a failed public renderer using an independently
reviewed official round. It does not substitute for the live pre-match refresh.
"""
import json
from datetime import timedelta
from pathlib import Path
from app.prospective_audit import timestamp
from .context_v3 import active_registry
from .france_standings_crosscheck import LEAGUE, validate
from .france_slate_v3 import SOURCE, assemble, card_kickoff

REVIEW = Path(__file__).resolve().parents[2] / 'docs/lfp-reviewed-public-round.json'
ARTICLE = 'https://ligue1.com/fr/articles/l1_article_6216-reprise-ou-et-quand-regarder-la-j15-ligue-1-2026-2027'


def apply(report, registry, scan_matches, now, review_path=REVIEW):
    if report.get('status') != 'fresh':
        return False
    live = report.get('france_official_calendar') or {}
    # Never overwrite positive live context or ignore a live discrepancy.
    if live.get('status') != 'unavailable':
        return False
    try:
        d = json.loads(review_path.read_text())
        current = report['current_standings']
        local = current['leagues'][LEAGUE]
        observed, stamp = timestamp(d['observed_at']), timestamp(current['as_of'])
        if (d['schema'] != 'lfp-reviewed-public-round-v1' or d['season'] != local['season']
                or d['table_source'] != SOURCE or d['calendar_source'] != SOURCE
                or d['corroborating_source'] != ARTICLE or d['time_basis'] != 'published_france_local_time'
                or d['source_updated_at'] is not None or not observed or not stamp
                or not observed <= now or not stamp <= now
                or now-min(observed, stamp) > timedelta(hours=24)
                or any(s.get('league_id') == LEAGUE and s.get('season') == local['season']
                       for s in active_registry(registry, now).get('snapshots', []))):
            return False
        archive = validate(local['standings'])
        table, cards = d['standings'], d['cards']
        if (len(table) != 18 or len({t['team_id'] for t in table}) != 18
                or set(archive) != {t['team_id'] for t in table}
                or any(any(type(t[k]) is not int or t[k] != archive[t['team_id']][k]
                           for k in ('points', 'played', 'wins', 'draws', 'losses'))
                       or not archive[t['team_id']]['rank_min'] <= t['rank'] <= archive[t['team_id']]['rank_max']
                       for t in table)):
            return False
        kicks = [card_kickoff(c, local['season'], now) for c in cards]
        if (len(cards) != 9 or not all(kicks) or min(kicks) <= now + timedelta(hours=2)
                or any(not c['source_url'].startswith('https://ligue1.com/fr/match/'+c['official_fixture_id']+'/')
                       or not c['source_url'].endswith('/stats') for c in cards)):
            return False
        snapshot, why = assemble(table, cards, local, min(observed, stamp), now, scan_matches, registry)
        if why != 'verified' or not snapshot:
            return False
        # Preserve the frozen official source, not a fictional live scrape.
        snapshot.update(reviewed_public_round=True, source_observed_at=observed.isoformat(),
                        source_updated_at=None, corroborating_source=ARTICLE)
        registry.setdefault('snapshots', []).append(snapshot)
        report['france_reviewed_public_round'] = dict(status='verified', source=SOURCE,
            corroborating_source=ARTICLE, observed_at=observed.isoformat(),
            archive_as_of=stamp.isoformat(), matching_clubs=18, matched_fixtures=9,
            new_api_calls=0, fresh_prematch_recheck_required=True)
        return True
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return False
