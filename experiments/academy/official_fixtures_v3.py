"""Read-only independent SPFL pre-match fixture verification.

Individual cards verify identity and kickoff; the slate assembler emits
a snapshot only when every club has exactly one official and provider fixture
in a complete current or imminent slate and the table has been reconciled.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import re
from urllib.request import Request, build_opener
from urllib.error import URLError
from zoneinfo import ZoneInfo
from .official_standings_v3 import LEAGUE, ALIASES, SOURCE as TABLE_SOURCE
from .complementary_v3 import NoRedirect
from .context_v3 import TARGETED_APPROVAL_DATE, SPFL_EUROPE_SOURCE, active_registry, verified_fixture
from app.prospective_audit import timestamp

SOURCE = "https://spfl.co.uk/league/premiership/fixtures"
COMPETITION = "William Hill Premiership"
# Fixed and publicly indexed SPFL club fixture pages. No dynamic URL guessing.
CLUB_SOURCES = {name:"https://spfl.co.uk/clubs/"+slug+"/fixtures" for name,slug in (
    ("St. Johnstone","st-johnstone"),("Rangers","rangers"),("Falkirk","falkirk"),
    ("Heart of Midlothian","heart-of-midlothian"),("Dundee FC","dundee"))}
# Regulation dated 29 July 2026, linked by the SPFL's 2026/27 rules page.
# C39: title; C18-C19: 12th relegated, 11th playoff. Only guaranteed
# direct survival (top 10) is modelled. The SPFL's 18 June 2026 FAQ
# explicitly confirms Conference League access from second and third; no cup redistribution.
RULES_SOURCE = "https://spfl.co.uk/admin/filemanager/images/shares/pdfs/MASTER%20-%20Rules%20and%20Regulations%20(CLEAN%20-%2029%20July%202026).pdf"
RULES_SEASON = "2026/2027"


def stake_boundaries():
    return [dict(rank=1,kind="title"),dict(rank=3,kind="conference"),dict(rank=10,kind="survival")]

LONDON = ZoneInfo("Europe/London")



class Cards(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = []
        self.card = None
        self.depth = 0
        self.capture = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "div":
            if self.card is not None:
                self.depth += 1
            elif "fixtures-list__group" in classes:
                self.card = {"id": attrs.get("data-fixture"), "state": attrs.get("data-state"),
                             "title": [], "day": [], "time": [], "teams": []}
                self.depth = 1
        if self.card is None:
            return
        field = None
        if tag == "p" and "fixtures-list__group__title" in classes:
            field = "title"
        elif tag == "p" and "fixtures-list__group__day" in classes:
            field = "day"
        elif tag == "dt":
            field = "time"
        elif tag == "a" and re.fullmatch(r"/clubs/[a-z0-9-]+/fixtures", attrs.get("href", "")):
            field = "teams"
        if field:
            self.capture = (tag, field, [])

    def handle_data(self, data):
        if self.capture:
            self.capture[2].append(data)

    def handle_endtag(self, tag):
        if self.card is None:
            return
        if self.capture and self.capture[0] == tag:
            _, field, words = self.capture
            self.card[field].append(" ".join("".join(words).split()))
            self.capture = None
        if tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self.cards.append(self.card)
                self.card = self.capture = None


def parse_spfl(html, cache, now):
    parser = Cards()
    parser.feed(html)
    lc = cache.get("leagues", {}).get(LEAGUE, {})
    teams = lc.get("teams", {})
    by_name = {v.get("team_name"): i for i,v in teams.items()}
    if lc.get("league_id") != LEAGUE or len(teams) != 12 or len(by_name)!=12:
        raise ValueError("official_roster_mismatch")
    cards = [c for c in parser.cards if c["state"]=="PreMatch" and c["title"]==[COMPETITION]]
    if not cards:
        raise ValueError("official_fixture_cards_missing")
    seen_ids = Counter(c["id"] for c in cards)
    result = []
    for c in cards:
        if (not re.fullmatch(r"g\d+", c["id"] or "") or seen_ids[c["id"]]!=1
            or len(c["day"])!=1 or len(c["time"])!=1 or len(c["teams"])!=2):
            continue
        home, away = [ALIASES.get(n,n) for n in c["teams"]]
        if home not in by_name or away not in by_name or home==away:
            continue
        try:
            day = re.sub(r"(\d)(st|nd|rd|th)\b",r"\1",c["day"][0])
            d = datetime.strptime(day+" "+c["time"][0], "%A %d %B %Y %H:%M")
        except ValueError:
            continue
        if d.strftime("%A") != day.split()[0]:
            continue
        year=d.year if d.month>=7 else d.year-1
        season=f"{year}/{year+1}"
        kick=d.replace(tzinfo=ZoneInfo("Europe/London")).astimezone(timezone.utc)
        if lc.get("season")!=season or not now<kick<now+timedelta(days=7):
            continue
        result.append(dict(official_fixture_id=c["id"],season=season,home_team_id=by_name[home],
                           away_team_id=by_name[away],kickoff_datetime_utc=kick.isoformat()))
    return result


def _fetch_html(url):
    request=Request(url,headers={"Accept":"text/html","User-Agent":"FootballAI-Scanner/1.0 (public league fixture verification)"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        if response.geturl()!=url or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected_official_response")
        raw=response.read(2_000_001)
        if len(raw)>2_000_000:raise ValueError("oversized_official_response")
        return raw.decode(response.headers.get_content_charset() or "utf-8")


def fetch_spfl():
    return _fetch_html(SOURCE)


def fetch_spfl_club(url):
    if url not in CLUB_SOURCES.values():
        raise ValueError("unapproved_club_source")
    return _fetch_html(url)


def supplement_cards(cards,cache,scan_matches,now,fetch_club):
    """At most three official club pages for the imminent complete provider slate."""
    diagnostic={"initial_cards":len(cards),"club_requests":0,"club_sources":[]}
    if not fetch_club or not isinstance(scan_matches,list):return cards,diagnostic
    lc=cache["leagues"][LEAGUE];roster=lc["teams"];season=lc["season"]
    league=[r for r in scan_matches if isinstance(r,dict) and
            (r.get("research_identity") or {}).get("league_id")==LEAGUE and
            r["research_identity"].get("season")==season]
    if any(not timestamp(r.get("kickoff_datetime_utc")) for r in league):return cards,diagnostic
    future=sorted((r for r in league if now<timestamp(r["kickoff_datetime_utc"])<now+timedelta(days=7)),
                  key=lambda r:timestamp(r["kickoff_datetime_utc"]))
    if len(future)<6:return cards,diagnostic
    slate=future[:6]; first=timestamp(slate[0]["kickoff_datetime_utc"]);last=timestamp(slate[-1]["kickoff_datetime_utc"])
    ids=Counter(r.get("match_id") for r in scan_matches if isinstance(r,dict))
    if (first>now+timedelta(hours=24) or last-first>timedelta(hours=72)
        or (len(future)>6 and timestamp(future[6]["kickoff_datetime_utc"])<=last)
        or Counter(r["research_identity"].get(k) for r in slate for k in ("home_team_id","away_team_id"))!=Counter(roster.keys())
        or any(r.get("status")!="not_started" or r.get("date_missing_from_provider") is not False
               or not r.get("match_id") or ids[r["match_id"]]!=1 for r in slate)):
        return cards,diagnostic
    def matches(c,r):
        return all(c[k]==r["research_identity"].get(k) for k in ("home_team_id","away_team_id","season")) and timestamp(c["kickoff_datetime_utc"])==timestamp(r["kickoff_datetime_utc"])
    out=list(cards); attempted=set()
    for r in slate:
        if any(matches(c,r) for c in out):continue
        ident=r["research_identity"]; teams={ident["home_team_id"],ident["away_team_id"]}
        # An alternative official fixture for either club before this kickoff
        # is conflicting evidence, not a missing card.
        kick=timestamp(r["kickoff_datetime_utc"])
        def conflict(c):
            return bool(teams & {c["home_team_id"],c["away_team_id"]}) and timestamp(c["kickoff_datetime_utc"])<=kick and not matches(c,r)
        if any(conflict(c) for c in out):continue
        for role in ("home_team_id","away_team_id"):
            url=CLUB_SOURCES.get(roster[ident[role]].get("team_name"))
            if not url or url in attempted or len(attempted)>=3:continue
            attempted.add(url)
            try:
                extra=parse_spfl(fetch_club(url),cache,now)
            except (ValueError,TypeError,KeyError,AttributeError,URLError,OSError,TimeoutError):
                continue
            hits=[c for c in extra if matches(c,r)]
            if len(hits)!=1 or any(conflict(c) for c in extra):continue
            if any(c["official_fixture_id"]==hits[0]["official_fixture_id"] for c in out):continue
            out.append({**hits[0],"source_url":url})
            diagnostic["club_sources"].append(url)
            break
    diagnostic["club_requests"]=len(attempted)
    return out,diagnostic


def assemble_daily_snapshot(report,cache,cards,scan_matches,registry,now):
    """Assemble a complete upcoming slate, not a guessed official matchweek.

    Same-day rounds are accepted as before. A spread-out slate is accepted
    only when both feeds show the same earliest six matches with every club
    playing once and no earlier or intervening fixture. Start within 24h;
    span at most 72h. A fresh same-day official table is always required.
    """
    registry=active_registry(registry,now)
    diagnostic={"status":"not_verified","source":SOURCE,"rules_source":RULES_SOURCE}
    report["official_round_collection"]=diagnostic
    try:
        table=report.get("official_table_crosscheck",{})
        lc=cache["leagues"][LEAGUE]
        season=lc["season"]; roster=set(lc["teams"])
        day=now.astimezone(LONDON).date()
        if season!=RULES_SEASON or len(roster)!=12:
            diagnostic["reason"]="rules_or_roster_unverified";return None
        if any(s.get("league_id")==LEAGUE and s.get("season")==season for s in registry.get("snapshots",[])):
            diagnostic["reason"]="explicit_snapshot_present";return None
        asof=timestamp(table.get("as_of"))
        if (table.get("status")!="verified" or table.get("completed_match_reconciled") is not True
                or table.get("official") is not True or table.get("source")!=TABLE_SOURCE
                or table.get("league_id")!=LEAGUE or table.get("season")!=season
                or not asof or not asof<=now or asof.astimezone(LONDON).date()!=day):
            diagnostic["reason"]="same_day_reconciled_table_required";return None
        standings=table["standings"]
        if (len(standings)!=12 or {r["team_id"] for r in standings}!=roster
                or [r["rank_min"] for r in standings]!=list(range(1,13))
                or any(r["rank_min"]!=r["rank_max"] or type(r["played"]) is not int or
                       type(r["points"]) is not int for r in standings)):
            diagnostic["reason"]="table_identity_or_rank_mismatch";return None
        daily=[c for c in cards if timestamp(c["kickoff_datetime_utc"]).astimezone(LONDON).date()==day]
        diagnostic["official_today_fixtures"]=len(daily)
        if not isinstance(scan_matches,list):
            diagnostic["reason"]="provider_calendar_unavailable";return None
        ids=Counter(r.get("match_id") for r in scan_matches if isinstance(r,dict))
        raw_league=[]
        for r in scan_matches:
            if not isinstance(r,dict):continue
            i=r.get("research_identity") or {}
            kick=timestamp(r.get("kickoff_datetime_utc"))
            if i.get("league_id")==LEAGUE and i.get("season")==season:
                if not kick:
                    diagnostic["reason"]="provider_fixture_time_missing";return None
                raw_league.append((kick,r))
        raw_today=[r for k,r in raw_league if k.astimezone(LONDON).date()==day]

        # A complete calendar-day slate is the original, narrow case.
        if len(daily)==6:
            selected=daily
            raw_selected=raw_today
            round_id="spfl-complete-date:"+day.isoformat()
            slate_kind="same_date"
        else:
            # Official matchweek IDs are not supplied by these cards. Prove a
            # complete first slate by chronology in BOTH feeds instead of
            # assuming which fixtures belong to a round.
            upcoming=sorted(cards,key=lambda c:timestamp(c["kickoff_datetime_utc"]))
            if len(upcoming)<6:
                seen={c[k] for c in upcoming for k in ("home_team_id","away_team_id")}
                diagnostic.update(reason="complete_next_official_slate_required",
                    official_upcoming_fixtures=len(upcoming),missing_roster_ids=sorted(roster-seen))
                return None
            selected=upcoming[:6]
            first=timestamp(selected[0]["kickoff_datetime_utc"])
            last=timestamp(selected[-1]["kickoff_datetime_utc"])
            if (not now<first<=now+timedelta(hours=24) or last-first>timedelta(hours=72)
                or last>=now+timedelta(days=7)):
                diagnostic["reason"]="next_slate_outside_prematch_window";return None
            # No seventh fixture at the boundary, incomplete or later slate.
            if len(upcoming)>6 and timestamp(upcoming[6]["kickoff_datetime_utc"])<=last:
                diagnostic["reason"]="ambiguous_official_slate_boundary";return None
            # A recently started match may invalidate the reconciled table.
            if any(k<=now and k.astimezone(LONDON).date()==day for k,_ in raw_league):
                diagnostic["reason"]="same_day_match_already_started";return None
            raw_selected=[r for k,r in raw_league if now<k<=last]
            round_id="spfl-complete-next-slate:"+first.isoformat()+"/"+last.isoformat()
            slate_kind="complete_next_slate"
        if (len(selected)!=6 or len({c["official_fixture_id"] for c in selected})!=6
                or Counter(c[k] for c in selected for k in ("home_team_id","away_team_id"))!=Counter(roster)
                or any(c["season"]!=season or timestamp(c["kickoff_datetime_utc"])<=now for c in selected)):
            diagnostic["reason"]="complete_unstarted_official_slate_required";return None
        if len(raw_selected)!=6:
            diagnostic["reason"]="complete_matching_provider_slate_required";return None
        matched=[]
        for c in selected:
            candidates=[r for r in raw_selected if all(r["research_identity"].get(k)==c[k] for k in ("season","home_team_id","away_team_id"))
                        and timestamp(r["kickoff_datetime_utc"])==timestamp(c["kickoff_datetime_utc"])]
            if len(candidates)!=1:
                diagnostic["reason"]="provider_fixture_mismatch";return None
            r=candidates[0];mid=r.get("match_id")
            if (not isinstance(mid,str) or not mid or ids[mid]!=1 or r.get("status")!="not_started"
                    or r.get("date_missing_from_provider") is not False):
                diagnostic["reason"]="provider_fixture_not_confirmed_prematch";return None
            reviews=[ev for ev in registry.get("fixture_checks",[]) if ev.get("match_id")==mid]
            if reviews and (len(reviews)!=1 or not verified_fixture({**r,"division":1},reviews[0],now)
                or reviews[0].get("official_fixture_id",c["official_fixture_id"])!=c["official_fixture_id"]):
                # A verified identical manual review is compatible; ambiguity
                # or a contradiction still prevents the automatic snapshot.
                diagnostic["reason"]="explicit_fixture_review_conflict";return None
            matched.append({**c,"match_id":mid,"round_id":round_id,"status":"not_started"})
        if len({r["match_id"] for r in matched})!=6:
            diagnostic["reason"]="provider_fixture_id_conflict";return None
        snapshot=dict(league_id=LEAGUE,season=season,division=1,verified=True,as_of=asof.isoformat(),
                      table_source=TABLE_SOURCE,calendar_source=SOURCE,calendar_sources=sorted({c.get("source_url",SOURCE) for c in selected}),rules_source=RULES_SOURCE,european_rules_source=SPFL_EUROPE_SOURCE,round_id=round_id,
                      standings=[dict(team_id=r["team_id"],rank=r["rank_min"],points=r["points"],played=r["played"]) for r in standings],
                      fixtures=matched,boundaries=stake_boundaries())
        diagnostic.update(status="verified",reason=None,round_id=round_id,matched_fixtures=6,slate_kind=slate_kind)
        return snapshot
    except (KeyError,AttributeError,TypeError,ValueError):
        diagnostic["reason"]="invalid_round_evidence";return None


def assemble_targeted_snapshot(report,cache,cards,scan_matches,registry,now):
    """Same-day SPFL fallback using exact independent cards, not a guessed round.

    Reuse the reconciled table and cards already fetched. In this adapter only
    matches on the same local calendar date as the candidate are combined;
    other split-day rounds require explicit round evidence. The context engine
    proves coverage of the specific target's direct competitors separately.
    """
    diag={"status":"not_verified","source":SOURCE}
    report["targeted_calendar_collection"]=diag
    if now.date().isoformat()<TARGETED_APPROVAL_DATE:return None
    try:
        table=report.get("official_table_crosscheck",{})
        lc=cache["leagues"][LEAGUE]; season=lc["season"]; roster=set(lc["teams"])
        day=now.astimezone(LONDON).date();asof=timestamp(table.get("as_of"))
        if (season!=RULES_SEASON or len(roster)!=12 or not asof or not asof<=now
                or now-asof>timedelta(hours=24) or table.get("status")!="verified"
                or table.get("official") is not True or table.get("completed_match_reconciled") is not True
                or table.get("source")!=TABLE_SOURCE or table.get("league_id")!=LEAGUE or table.get("season")!=season):
            diag["reason"]="fresh_reconciled_official_table_required";return None
        if any(s.get("league_id")==LEAGUE and s.get("season")==season
               for s in active_registry(registry,now).get("snapshots",[])):
            diag["reason"]="explicit_snapshot_present";return None
        standings=table["standings"]
        if (len(standings)!=12 or {r["team_id"] for r in standings}!=roster
            or [r["rank_min"] for r in standings]!=list(range(1,13))
            or any(r["rank_min"]!=r["rank_max"] or type(r["played"]) is not int or type(r["points"]) is not int for r in standings)):
            diag["reason"]="table_identity_or_rank_mismatch";return None
        if not isinstance(scan_matches,list):return None
        raw=[];ids=Counter(r.get("match_id") for r in scan_matches if isinstance(r,dict))
        for r in scan_matches:
            if not isinstance(r,dict):continue
            ident=r.get("research_identity") or {}
            if ident.get("league_id")!=LEAGUE or ident.get("season")!=season:continue
            kick=timestamp(r.get("kickoff_datetime_utc"))
            if not kick:return None
            # No inference from live points or intervening matches after the
            # table timestamp. The next fresh reconciliation can unblock it.
            if asof<kick<=now or (kick<=now and kick.astimezone(LONDON).date()==day and r.get("status")!="finished"):
                diag["reason"]="match_started_since_table";return None
            if kick.astimezone(LONDON).date()==day and kick>now:
                raw.append(r)
        round_id="spfl-targeted-date:"+day.isoformat()
        selected=[c for c in cards if timestamp(c["kickoff_datetime_utc"]).astimezone(LONDON).date()==day]
        if not selected:
            diag["reason"]="no_upcoming_same_day_official_cards";return None
        if any(n!=1 for n in Counter(c[k] for c in selected for k in ("home_team_id","away_team_id")).values()):
            diag["reason"]="conflicting_official_cards";return None
        matched=[]
        for c in selected:
            h,a=c["home_team_id"],c["away_team_id"]
            if c.get("season")!=season or h==a or not {h,a}<=roster:return None
            matches=[r for r in raw if all(r["research_identity"].get(k)==c[k] for k in ("season","home_team_id","away_team_id"))
                  and timestamp(r["kickoff_datetime_utc"])==timestamp(c["kickoff_datetime_utc"])]
            if len(matches)!=1:continue
            r=matches[0];mid=r.get("match_id")
            if (not mid or ids[mid]!=1 or r.get("status")!="not_started" or r.get("date_missing_from_provider") is not False):continue
            # A second provider fixture for either club today is ambiguous.
            if any(other is not r and {h,a}.intersection((other["research_identity"].get("home_team_id"),other["research_identity"].get("away_team_id"))) for other in raw):continue
            reviews=[ev for ev in registry.get("fixture_checks",[]) if ev.get("match_id")==mid]
            if reviews and (len(reviews)!=1 or not verified_fixture({**r,"division":1},reviews[0],now)
                or reviews[0].get("official_fixture_id",c["official_fixture_id"])!=c["official_fixture_id"]):continue
            matched.append({**c,"match_id":mid,"round_id":round_id,"status":"not_started"})
        if (not matched or len({c["official_fixture_id"] for c in matched})!=len(matched)
            or any(n!=1 for n in Counter(c[k] for c in matched for k in ("home_team_id","away_team_id")).values())):
            diag["reason"]="ambiguous_or_missing_cards";return None
        snapshot=dict(league_id=LEAGUE,season=season,division=1,verified=True,completed_match_reconciled=True,
            calendar_mode="targeted",as_of=asof.isoformat(),table_source=TABLE_SOURCE,calendar_source=SOURCE,
            calendar_sources=sorted({c.get("source_url",SOURCE) for c in matched}),rules_source=RULES_SOURCE,european_rules_source=SPFL_EUROPE_SOURCE,round_id=round_id,
            standings=[dict(team_id=r["team_id"],rank=r["rank_min"],points=r["points"],played=r["played"]) for r in standings],
            fixtures=matched,boundaries=stake_boundaries())
        diag.update(status="collected",matched_fixtures=len(matched),round_id=round_id)
        return snapshot
    except (KeyError,AttributeError,TypeError,ValueError):
        diag["reason"]="invalid_targeted_evidence";return None


def collect(report,cache,registry,now,fetch=fetch_spfl,*,scan_matches=None,fetch_club=None):
    rows=[r for r in report.get("rows",[]) if r.get("research_identity",{}).get("league_id")==LEAGUE]
    if report.get("status")!="fresh" or not rows:
        return registry
    try:
        cards=parse_spfl(fetch(),cache,now)
    except (ValueError,TypeError,KeyError,AttributeError,URLError,OSError,TimeoutError):
        report["official_fixture_collection"]={"status":"unavailable","source":SOURCE}
        return registry
    cards,supplement=supplement_cards(cards,cache,scan_matches,now,fetch_club)
    original=registry.get("fixture_checks",[])
    existing={c.get("match_id") for c in original}
    added={}
    conflicts=set()
    # Same fixture may appear under both methods; inconsistent identities for
    # one ID, or multiple provider IDs for one official fixture, are rejected.
    provider={}
    for r in rows:
        mid=r.get("match_id")
        key=(r.get("division"),r.get("research_identity"),timestamp(r.get("kickoff_datetime_utc")))
        if mid in provider and provider[mid]!=key:conflicts.add(mid)
        provider[mid]=key
    for mid,(division,ident,kick) in provider.items():
        if mid in existing or mid in conflicts or division!=1 or not kick:continue
        matched=[c for c in cards if all(c.get(k)==ident.get(k) for k in ("season","home_team_id","away_team_id"))
                 and timestamp(c["kickoff_datetime_utc"])==kick]
        if len(matched)!=1:continue
        c=matched[0]
        check=dict(match_id=mid,research_identity=ident,kickoff_datetime_utc=kick.isoformat(),
                   division=1,competition_type="league",confirmed=True,source_url=c.get("source_url",SOURCE),
                   official_fixture_id=c["official_fixture_id"],reviewed_at=now.isoformat(),
                   note="Exact official pre-match card; no full round or stake inferred.")
        r=next(r for r in rows if r.get("match_id")==mid)
        if verified_fixture(r,check,now):added[mid]=check
    by_official=Counter(c["official_fixture_id"] for c in added.values())
    checks=[c for c in added.values() if by_official[c["official_fixture_id"]]==1]
    report["official_fixture_collection"]={"status":"collected","source":SOURCE,
        "official_cards":len(cards),"verified_matches":len(checks),**supplement}
    snapshot=assemble_daily_snapshot(report,cache,cards,scan_matches,registry,now)
    if snapshot is None and now.date().isoformat()>=TARGETED_APPROVAL_DATE:
        snapshot=assemble_targeted_snapshot(report,cache,cards,scan_matches,registry,now)
    return {**registry,"fixture_checks":[*original,*checks],
            "snapshots":[*registry.get("snapshots",[]),*([snapshot] if snapshot else [])]}
