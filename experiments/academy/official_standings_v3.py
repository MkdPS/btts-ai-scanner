"""Public official table cross-check, independent from match admission.

The source's own timestamp and the exact provider roster must agree. A table
alone does not establish a sporting stake; no official calendar is inferred.
"""
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.request import Request, build_opener
from urllib.error import URLError
from zoneinfo import ZoneInfo
import re
from app.prospective_audit import timestamp

from .complementary_v3 import NoRedirect
from .recent_standings_results import reconcile_recent, fetch_played

LEAGUE = "l_1LMdEO"
SOURCE = "https://spfl.co.uk/league/premiership/table"
SOURCE_PATH = "/league/premiership/table"
HEADERS = ["Pos", "Team", "Pld", "Gd", "Pts"]
ALIASES = {"Dundee": "Dundee FC"}


class Tables(HTMLParser):
    """Extract table cells and the immediately following source timestamp/link."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = self.row = self.cell = self.paragraph = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = {"rows": [], "timestamps": [], "links": []}
            self.tables.append(self.table)
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag == "p" and self.table is None and self.tables:
            self.paragraph = []
        elif tag == "a" and self.table is None and self.tables:
            href = dict(attrs).get("href", "").strip()
            self.tables[-1]["links"].append(href)

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.paragraph is not None:
            self.paragraph.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table["rows"].append(self.row)
            self.row = None
        elif tag == "table":
            self.table = self.row = self.cell = None
        elif tag == "p" and self.paragraph is not None:
            value = " ".join("".join(self.paragraph).split())
            if value.startswith("Updated at"):
                self.tables[-1]["timestamps"].append(value)
            self.paragraph = None


def parse_spfl(html, cache, now):
    parser = Tables()
    parser.feed(html)
    tables = [t for t in parser.tables if t["rows"] and t["rows"][0] == HEADERS
              and SOURCE_PATH in t["links"]]
    if len(tables) != 1 or len(tables[0]["timestamps"]) != 1:
        raise ValueError("ambiguous_official_table")
    table = tables[0]
    stamp = datetime.strptime(table["timestamps"][0], "Updated at %d/%m/%Y at %H:%M")
    as_of = stamp.replace(tzinfo=ZoneInfo("Europe/London")).astimezone(timezone.utc)
    if not as_of <= now or now-as_of > timedelta(hours=24):
        raise ValueError("stale_official_table")
    lc = cache.get("leagues", {}).get(LEAGUE, {})
    year = as_of.year if as_of.month >= 7 else as_of.year-1
    season = f"{year}/{year+1}"
    if lc.get("league_id") != LEAGUE or lc.get("season") != season:
        raise ValueError("official_season_mismatch")
    teams = lc.get("teams", {})
    by_name = {v.get("team_name"): i for i,v in teams.items()}
    if len(teams) != 12 or len(by_name) != 12:
        raise ValueError("official_roster_mismatch")
    rows = []
    for rank, record in enumerate(table["rows"][1:], 1):
        if len(record) != 5:
            raise ValueError("invalid_official_row")
        position, name, played, gd, points = record
        name = ALIASES.get(name, name)
        if name not in by_name or not all(re.fullmatch(r"-?\d+", v) for v in (position,played,gd,points)):
            raise ValueError("official_identity_mismatch")
        position, played, gd, points = map(int,(position,played,gd,points))
        if position != rank or not 1 <= played <= 38 or points > 3*played:
            raise ValueError("invalid_official_row")
        rows.append(dict(team_id=by_name[name],team_name=name,rank_min=rank,rank_max=rank,
                         played=played,goal_difference=gd,points=points))
    if (len(rows)!=12 or {r["team_id"] for r in rows}!=set(teams)
        or [r["points"] for r in rows]!=sorted((r["points"] for r in rows),reverse=True)
        or sum(r["played"] for r in rows)%2 or sum(r["goal_difference"] for r in rows)!=0):
        raise ValueError("inconsistent_official_table")
    return dict(league_id=LEAGUE,season=season,source=SOURCE,official=True,as_of=as_of.isoformat(),standings=rows)


def fetch_spfl():
    request = Request(SOURCE, headers={"Accept":"text/html","User-Agent":"FootballAI-Scanner/1.0 (public league table verification)"})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        if response.geturl()!=SOURCE or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected_official_response")
        raw=response.read(2_000_001)
        if len(raw)>2_000_000:raise ValueError("oversized_official_response")
        return raw.decode(response.headers.get_content_charset() or "utf-8")


def enrich(report, cache, now, fetch=fetch_spfl, *, fetch_recent=fetch_played, api_key=None, previous=None):
    if report.get("status")!="fresh" or not any(r.get("research_identity",{}).get("league_id")==LEAGUE for r in report.get("rows",[])):
        return report
    try:
        table=parse_spfl(fetch(),cache,now)
    except (ValueError,TypeError,KeyError,AttributeError,URLError,OSError,TimeoutError):
        report["official_table_crosscheck"]={"status":"unavailable","source":SOURCE}
        return report
    # Official sites may display projected live points. Reconcile *all* clubs
    # with a separately completed-match archive before promoting a table.
    # An unreconciled table is still useful as a diagnostic, not as pre-match points.
    rows=table["standings"]
    by_id={r["team_id"]:r for r in rows}
    local=report.get("current_standings",{}).get("leagues",{}).get(LEAGUE,{})
    local_rows=local.get("standings",[])
    own={r["team_id"]:r for r in local_rows}
    def values(r):
        return tuple(r.get(k) for k in ("played","goal_difference","points"))
    differences=[dict(team_id=i,team_name=v["team_name"],source_played=v["played"],
                      source_points=v["points"],archive_played=own.get(i,{}).get("played"),
                      archive_points=own.get(i,{}).get("points"))
                 for i,v in by_id.items() if values(v)!=values(own.get(i,{}))]
    reconciled=(local.get("season")==table["season"] and len(local_rows)==len(own)==len(by_id)
                and set(own)==set(by_id) and not differences)
    # A same-day result may legitimately be newer than the daily archive.
    # Keep the original archive comparison visible, and do not patch its statistics.
    supplement=None
    recent_attempt={}
    if not reconciled and local.get("season")==table["season"] and len(local_rows)==len(own)==len(by_id):
        # One retry in the existing last-hour cycle for a structurally eligible
        # fixture, without creating any additional scheduled scan.
        priority_since=None
        for row in report.get("rows",[]):
            ident=row.get("research_identity") or {}
            kick=timestamp(row.get("kickoff_datetime_utc"))
            if (ident.get("league_id")==LEAGUE and ident.get("season")==table["season"]
                    and row.get("structural_admission") is True and not row.get("fixture_hold")
                    and not row.get("negative_top_evidence") and not row.get("history_refresh_required")
                    and kick and timedelta(minutes=10)<kick-now<=timedelta(minutes=60)):
                start=kick-timedelta(minutes=60)
                priority_since=max(priority_since,start) if priority_since else start
        prior_table=previous.get("official_table_crosscheck") if isinstance(previous,dict) else None
        supplement=reconcile_recent(own,by_id,cache,table,now,fetch_recent,api_key,
            previous=prior_table.get("recent_result_cache") if isinstance(prior_table,dict) else None,
            attempt=recent_attempt,priority_since=priority_since)
    reconciled=reconciled or supplement is not None
    affected={i for i,v in by_id.items() if type(own.get(i,{}).get("played")) is int and v["played"]>own[i]["played"]}
    report["official_table_crosscheck"]={"status":"verified" if reconciled else "source_not_reconciled",
        **table,"completed_match_reconciled":reconciled,"differences":differences,"recent_result_reconciliation":supplement}
    if recent_attempt:
        report["official_table_crosscheck"]["recent_result_cache"]=recent_attempt
    for r in report["rows"]:
        ident=r["research_identity"]
        if ident.get("league_id")!=LEAGUE or ident.get("season")!=table["season"]:continue
        # Recent form must wait for the full historical refresh. The official
        # table is not a substitute for the previous-five factual checks.
        if affected.intersection((ident.get("home_team_id"),ident.get("away_team_id"))):
            r["history_refresh_required"]=True
            r["missing"]=list(dict.fromkeys([*(r.get("missing") or []),"recent_history_refresh"]))
        side=r["side"]; target=by_id.get(ident.get(side+"_team_id"));other=by_id.get(ident.get(("away" if side=="home" else "home")+"_team_id"))
        if not target or not other or target is other:continue
        old=r.get("current_points")
        if not reconciled:
            if isinstance(old,dict):
                r["current_points"]={**old,"official_crosscheck":{"source":SOURCE,"as_of":table["as_of"],
                    "status":"source_not_reconciled","target_points":target["points"],"opponent_points":other["points"],
                    "different_clubs":len(differences)}}
            continue
        points=target["points"]
        archive_delta=None
        if isinstance(old,dict) and isinstance(old.get("target"),dict):
            archive_delta=points-old["target"]["points"]
        r["current_points"]={"source":SOURCE,"official":True,"as_of":table["as_of"],
            "target":target,"opponent":other,
            "gap_above":min((v["points"]-points for v in rows if v["points"]>points),default=None),
            "gap_below":min((points-v["points"] for v in rows if v["points"]<points),default=None),
            "archive_target_points_delta":archive_delta}
        r["archive_current_points"]=old
    return report
