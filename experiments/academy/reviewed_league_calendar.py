"""Reconcile a dated official league calendar with current scan identities.

No new source observations are manufactured. A changed provider kickoff
is explicitly held until the two sources agree; never silently retime it.
"""
import json
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from app.prospective_audit import timestamp
from .context_v3 import official_url, verified_fixture

UAE = Path(__file__).resolve().parents[2] / 'docs/uae-reviewed-calendar.json'
ES2 = Path(__file__).resolve().parents[2] / 'docs/spain-d2-reviewed-calendar.json'
# Independent profiles prevent cross-league or wrong-round substitutions.
UAE_PROFILE = ('l_0aEfof', 1, 'ADNOC Pro League', 'Asia/Dubai', 7, None, 'reviewed_league_calendar')
ES2_PROFILE = ('l_3kyHLd', 2, 'LALIGA HYPERMOTION', 'Europe/Madrid', 11, '2026/2027', 'spain_d2_reviewed_calendar')
IDENTITY = ('league_id', 'season', 'home_team_id', 'away_team_id')


def apply(report, registry, scan_matches, now, path=None, *, archive=None, fetch_segunda=None, fetch_segunda_recent=None):
    if path is None:
        _apply(report, registry, scan_matches, now, UAE, UAE_PROFILE)
        _apply(report, registry, scan_matches, now, ES2, ES2_PROFILE)
        from .reviewed_segunda_context import apply as apply_segunda_context
        from .live_segunda_context import apply as apply_live_segunda
        if fetch_segunda is None or not apply_live_segunda(report, registry, archive, scan_matches, now, fetch_segunda, fetch_recent=fetch_segunda_recent):
            apply_segunda_context(report, registry, now)
    else:
        _apply(report, registry, scan_matches, now, path, ES2_PROFILE if path == ES2 else UAE_PROFILE)


def _apply(report, registry, scan_matches, now, path, profile):
    expected_league, expected_division, competition, zone, count, expected_season, report_key = profile
    if report.get('status') != 'fresh' or not isinstance(scan_matches, list):
        return
    try:
        d = json.loads(path.read_text())
        league, season, division = d['league_id'], d['season'], d['division']
        obs = timestamp(d['observed_at'])
        if (d['schema'] != 'academy-reviewed-league-calendar-v1' or league != expected_league or division != expected_division
                or d['competition'] != competition or d['timezone'] != zone
                or (expected_season and season != expected_season)
                or (league == 'l_3kyHLd' and d['round'] != 20)
                or not obs or not obs <= now or now-obs > timedelta(days=7)
                or not all(official_url(d[k], league) for k in ('source_url','corroborating_source'))):
            return
        facts = d['fixtures']
        if (not isinstance(facts,list) or len(facts)!=count or len({f['match_id'] for f in facts})!=count
                or len({f['research_identity'][k] for f in facts for k in ('home_team_id','away_team_id')})!=2*count):
            return
        for f in facts:
            i=f['research_identity']; kick=timestamp(f['kickoff_datetime_utc']); local=timestamp(f['official_local_kickoff'])
            if (not all(isinstance(i.get(k),str) and i[k] for k in IDENTITY)
                    or (i['league_id'],i['season'])!=(league,season) or not kick or not local or kick!=local
                    or local.utcoffset()!=kick.astimezone(ZoneInfo(d['timezone'])).utcoffset()
                    or not obs<kick<=obs+timedelta(days=7)):
                return
        by_id=defaultdict(list)
        for r in scan_matches:
            if isinstance(r,dict) and isinstance(r.get('match_id'),str):
                by_id[r['match_id']].append(r)
        counts=Counter(); details=[]; holds={}; checks=[]
        existing=registry.get('fixture_checks',[])
        for f in facts:
            mid=f['match_id']; i=f['research_identity']; expected=timestamp(f['kickoff_datetime_utc'])
            if expected<=now:
                continue
            item=dict(match_id=mid, research_identity=i, official_kickoff_datetime_utc=expected.isoformat())
            hits=by_id[mid]
            if len(hits)!=1 or hits[0].get('research_identity')!=i:
                item['status']='identity_unconfirmed'
            else:
                r=hits[0]; kick=timestamp(r.get('kickoff_datetime_utc'))
                if (not kick or kick<=now or r.get('status')!='not_started' or r.get('date_missing_from_provider') is not False):
                    item['status']='provider_unconfirmed'
                elif kick!=expected:
                    item.update(status='kickoff_disagreement',provider_kickoff_datetime_utc=kick.isoformat())
                    holds[mid]=dict(status='official_kickoff_disagreement',source_url=d['source_url'],
                                    reviewed_at=obs.isoformat(),official_kickoff_datetime_utc=expected.isoformat(),
                                    provider_kickoff_datetime_utc=kick.isoformat())
                else:
                    check=dict(match_id=mid,research_identity=i,kickoff_datetime_utc=expected.isoformat(),division=division,
                               competition_type='league',confirmed=True,source_url=d['source_url'],
                               corroborating_source=d['corroborating_source'],reviewed_at=obs.isoformat())
                    old=[c for c in existing if c.get('match_id')==mid]
                    if old and (len(old)!=1 or not verified_fixture({**r,'division':division},old[0],now)):
                        item['status']='existing_review_conflict'
                    else:
                        if not old:checks.append(check)
                        item['status']='fixture_verified'
            counts[item['status']]+=1;details.append(item)
        registry.setdefault('fixture_checks',[]).extend(checks)
        for r in report.get('rows',[]):
            if r.get('match_id') in holds and r.get('research_identity',{}).get('league_id')==league:
                if not r.get('fixture_hold'):
                    r['fixture_hold']=holds[r['match_id']]
                if 'league_fixture_verification' not in r.get('missing',[]):
                    r.setdefault('missing',[]).append('league_fixture_verification')
        report[report_key]=dict(league_id=league,round=d['round'],source_url=d['source_url'],
            observed_at=obs.isoformat(),counts=dict(counts),fixtures=details,new_api_calls=0)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return
