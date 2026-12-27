"""Read-only independent SPFL pre-match fixture verification.

The visible fixture cards do not identify a complete matchday. Consequently
this collector verifies fixture identity and kickoff, never sporting stakes.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import re
from urllib.request import Request, build_opener
from urllib.error import URLError
from zoneinfo import ZoneInfo
from .official_standings_v3 import LEAGUE, ALIASES
from .complementary_v3 import NoRedirect
from .context_v3 import verified_fixture
from app.prospective_audit import timestamp

SOURCE = "https://spfl.co.uk/league/premiership/fixtures"
COMPETITION = "William Hill Premiership"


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


def fetch_spfl():
    request=Request(SOURCE,headers={"Accept":"text/html","User-Agent":"FootballAI-Scanner/1.0 (public league fixture verification)"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        if response.geturl()!=SOURCE or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected_official_response")
        raw=response.read(2_000_001)
        if len(raw)>2_000_000:raise ValueError("oversized_official_response")
        return raw.decode(response.headers.get_content_charset() or "utf-8")


def collect(report,cache,registry,now,fetch=fetch_spfl):
    rows=[r for r in report.get("rows",[]) if r.get("research_identity",{}).get("league_id")==LEAGUE]
    if report.get("status")!="fresh" or not rows:
        return registry
    try:
        cards=parse_spfl(fetch(),cache,now)
    except (ValueError,TypeError,KeyError,AttributeError,URLError,OSError,TimeoutError):
        report["official_fixture_collection"]={"status":"unavailable","source":SOURCE}
        return registry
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
                   division=1,competition_type="league",confirmed=True,source_url=SOURCE,
                   official_fixture_id=c["official_fixture_id"],reviewed_at=now.isoformat(),
                   note="Exact official pre-match card; no full round or stake inferred.")
        r=next(r for r in rows if r.get("match_id")==mid)
        if verified_fixture(r,check,now):added[mid]=check
    by_official=Counter(c["official_fixture_id"] for c in added.values())
    checks=[c for c in added.values() if by_official[c["official_fixture_id"]]==1]
    report["official_fixture_collection"]={"status":"collected","source":SOURCE,
        "official_cards":len(cards),"verified_matches":len(checks)}
    return {**registry,"fixture_checks":[*original,*checks]}
