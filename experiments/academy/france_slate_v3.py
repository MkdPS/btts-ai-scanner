"""Reconcile LFP visible day/round headings, Paris time and provider fixtures.

A full unstarted round only; completed/postponed/missing cards fail closed.
No source publication timestamp is invented; archived reconciliation time
is deliberately used for the 24-hour freshness gate.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import re
from app.prospective_audit import timestamp
from .context_v3 import active_registry, verified_fixture
from .france_stake_rules_v3 import approved_rules, LEAGUE
PARIS=ZoneInfo("Europe/Paris")
SOURCE="https://ligue1.com/fr/calendar/ligue1"
DAYS="lundi mardi mercredi jeudi vendredi samedi dimanche".split()
MONTHS={"jan":1,"janv":1,"févr":2,"fév":2,"mars":3,"avr":4,"mai":5,"juin":6,"juil":7,"août":8,"sept":9,"oct":10,"nov":11,"déc":12}


def card_kickoff(card,season,now):
    day=re.fullmatch(r"(\w+) (\d{1,2}) ([\w]+)\.?",card.get("displayed_day",""))
    time=re.fullmatch(r"(\d{1,2})H(\d{2})?",card.get("displayed_time",""))
    if not day or not time or day[1] not in DAYS or day[3] not in MONTHS:
        return None
    local_now=now.astimezone(PARIS)
    candidates=[]
    for year in map(int,season.split("/")):
        try:
            local=datetime(year,MONTHS[day[3]],int(day[2]),int(time[1]),int(time[2] or 0),tzinfo=PARIS)
        except ValueError:
            continue
        if local.weekday()==DAYS.index(day[1]) and local_now<local<=local_now+timedelta(days=7):
            # Reject ambiguous/nonexistent DST local time.
            if local.replace(fold=0).utcoffset()!=local.replace(fold=1).utcoffset():
                continue
            candidates.append(local.astimezone(timezone.utc))
    return candidates[0] if len(candidates)==1 else None


def assemble(table,cards,local,stamp,now,scan_matches,registry):
    try:
        season=local["season"]
        rules=approved_rules(LEAGUE,season,1,now)
        if not rules or not stamp<=now or now-stamp>timedelta(hours=24):
            return None,"unapproved_or_stale_rules"
        if any(s.get("league_id")==LEAGUE and s.get("season")==season
               for s in active_registry(registry,now).get("snapshots",[])):
            return None,"explicit_snapshot_present"
        rounds={c.get("displayed_round") for c in cards}
        if len(rounds)!=1 or not isinstance(next(iter(rounds)),str):
            return None,"missing_or_conflicting_round"
        round_label=re.fullmatch(r"Journée (\d{1,2})",next(iter(rounds)))
        if not round_label or not 1<=int(round_label[1])<=34:
            return None,"missing_or_conflicting_round"
        nr=int(round_label[1])
        ids=[t["team_id"] for t in table]
        if (len(ids)!=18 or len(set(ids))!=18 or len(cards)!=9
            or Counter(c[k] for c in cards for k in ("home_team_id","away_team_id"))!=Counter(ids)
            or len({c["official_fixture_id"] for c in cards})!=9
            or [t["rank"] for t in table]!=list(range(1,19))
            or any(t["played"]!=nr-1 for t in table)):
            return None,"incomplete_or_already_started_round"
        kicks=[card_kickoff(c,season,now) for c in cards]
        if not all(kicks) or max(kicks)-min(kicks)>timedelta(hours=72):
            return None,"missing_or_invalid_card_date"
        if not isinstance(scan_matches,list):
            return None,"provider_calendar_unavailable"
        provider=[]
        for r in scan_matches:
            ident=r.get("research_identity") or {}
            if ident.get("league_id")!=LEAGUE or ident.get("season")!=season:
                continue
            k=timestamp(r.get("kickoff_datetime_utc"))
            if not k:return None,"provider_time_missing"
            if now<k<=max(kicks):provider.append((r,k))
            if k<=now and k.astimezone(PARIS).date()==now.astimezone(PARIS).date():
                return None,"same_day_fixture_already_started"
        if len(provider)!=9:
            return None,"provider_slate_mismatch"
        ids_count=Counter(r.get("match_id") for r in scan_matches)
        round_id=f"lfp:{season}:{nr}"
        matched=[]
        for c,k in zip(cards,kicks):
            hits=[r for r,rk in provider if rk==k and all(
                r["research_identity"].get(v)==c[v] for v in ("home_team_id","away_team_id"))]
            if len(hits)!=1:return None,"provider_identity_or_time_mismatch"
            r=hits[0];mid=r.get("match_id")
            if not mid or ids_count[mid]!=1 or r.get("status")!="not_started" or r.get("date_missing_from_provider") is not False:
                return None,"provider_fixture_unconfirmed"
            checks=[v for v in registry.get("fixture_checks",[]) if v.get("match_id")==mid]
            if checks and (len(checks)!=1 or not verified_fixture({**r,"division":1},checks[0],now)
                or checks[0].get("official_fixture_id",c["official_fixture_id"])!=c["official_fixture_id"]):
                return None,"explicit_fixture_review_conflict"
            matched.append(dict(c,match_id=mid,round_id=round_id,status="not_started",
                                kickoff_datetime_utc=k.isoformat()))
        return dict(league_id=LEAGUE,season=season,division=1,verified=True,as_of=stamp.isoformat(),
                    table_source=SOURCE,calendar_source=SOURCE,calendar_mode="complete_round",round_id=round_id,
                    calendar_sources=[c["source_url"] for c in cards],standings=table,fixtures=matched,**rules),"verified"
    except (ValueError,TypeError,KeyError,AttributeError):
        return None,"invalid_slate_evidence"
