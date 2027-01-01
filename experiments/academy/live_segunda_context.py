"""Observe LaLiga's public table anew for same-day Segunda round-20 rows.

The dated review is a fixed pre-round baseline, never re-dated. Each new
observation must reconcile all 22 clubs and all finished round fixtures to
the domestic final-score archive or a limited same-day provider result check.
No projected/live points; no archive mutations or paid source.
"""
from datetime import timedelta
from html.parser import HTMLParser
from urllib.request import Request, build_opener
from urllib.parse import urlencode
from urllib.error import URLError
from email.utils import parsedate_to_datetime
from collections import Counter
import json
import re
from app.prospective_audit import timestamp
from .complementary_v3 import NoRedirect
from .context_v3 import verified_fixture
from .reviewed_segunda_context import (TABLE, LEAGUE, SEASON, TABLE_SOURCE, ROUND_SOURCE,
    RULES_SOURCE, RULES_BASIS, FIELDS, boundaries, valid_rules, fresh)

HEADING = "Tabla de clasificación de LALIGA HYPERMOTION 2026/27"
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class StandingsHTML(HTMLParser):
    """Read the actual LaLiga div cells, ignoring mobile club abbreviations.

    The page uses data-position, data-team (shield-desktop), data-data, not
    HTML tables. Group cells only when they have the same direct parent.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.rows, self.headings = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        a = dict(attrs)
        roles = [k for k in ("data-position", "data-team", "data-data") if a.get(k) == "true"]
        self.stack.append(dict(tag=tag, role=roles[0] if len(roles)==1 else None,
            desktop="shield-desktop" in a.get("class","").split(), text=[], cells=[]))

    def handle_startendtag(self, tag, attrs):
        if tag not in VOID:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_data(self, data):
        desktop = any(n["desktop"] for n in self.stack)
        for n in self.stack:
            if n["tag"] == "h1" or (n["role"] and (n["role"]!="data-team" or desktop)):
                n["text"].append(data)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1]["tag"] != tag:
            # Browser HTML allows optional end tags; fail closed on malformed
            # table-cell structure, but do not misread unrelated page content.
            found = next((i for i in range(len(self.stack)-1,-1,-1)
                          if self.stack[i]["tag"]==tag),None)
            if found is None:
                return
            del self.stack[found+1:]
        n = self.stack.pop()
        value = " ".join("".join(n["text"]).split())
        if n["tag"]=="h1":
            self.headings.append(value)
        if n["role"] and self.stack:
            self.stack[-1]["cells"].append((n["role"],value))
        cells = n["cells"]
        if cells and cells[0][0]=="data-position" and re.fullmatch(r"[0-9]+",cells[0][1]):
            self.rows.append(cells)


def parse_table(html, reviewed):
    parser = StandingsHTML()
    parser.feed(html)
    parser.close()
    if parser.headings.count(HEADING)!=1 or len(parser.rows)!=22:
        raise ValueError("unrecognized_segunda_table")
    names = {r["official_name"]:r["team_id"] for r in reviewed}
    if len(names)!=22 or len(set(names.values()))!=22:
        raise ValueError("ambiguous_reviewed_roster")
    rows = []
    for rank,cells in enumerate(parser.rows,1):
        if [k for k,v in cells] != ["data-position","data-team"]+["data-data"]*8:
            raise ValueError("invalid_segunda_columns")
        position,name,*values = [v for k,v in cells]
        if (int(position)!=rank or name not in names or
            not all(re.fullmatch(r"[0-9]+",v) for v in values[:-1])
            or not re.fullmatch(r"[+-]?[0-9]+",values[-1])):
            raise ValueError("invalid_segunda_row")
        stats = dict(zip(FIELDS,map(int,values)))
        if (stats["played"]!=stats["wins"]+stats["draws"]+stats["losses"]
            or stats["points"]!=3*stats["wins"]+stats["draws"]
            or stats["goal_difference"]!=stats["goals_for"]-stats["goals_against"]):
            raise ValueError("inconsistent_segunda_row")
        rows.append(dict(rank=rank,team_id=names[name],official_name=name,**stats))
    if (len({r["team_id"] for r in rows})!=22
        or [r["points"] for r in rows]!=sorted((r["points"] for r in rows),reverse=True)):
        raise ValueError("invalid_segunda_roster")
    return rows


def fetch_table(now):
    request = Request(TABLE_SOURCE, headers={"Accept":"text/html","Cache-Control":"no-cache",
        "Pragma":"no-cache","User-Agent":"FootballAI-Scanner/1.0 (public league table verification)"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        if response.geturl()!=TABLE_SOURCE or response.headers.get_content_type()!="text/html":
            raise ValueError("unexpected_segunda_response")
        # Never turn an old cached response into a current observation.
        received = parsedate_to_datetime(response.headers["Date"])
        age = int(response.headers.get("Age","0"))
        if age<0 or age>300 or abs((received-now).total_seconds())>300:
            raise ValueError("stale_segunda_response")
        raw = response.read(5_000_001)
        if len(raw)>5_000_000:
            raise ValueError("oversized_segunda_response")
        return raw.decode(response.headers.get_content_charset() or "utf-8")


PROVIDER_SOURCE = "https://api.pitchapi.dev/v1/leagues/l_3kyHLd/matches"


def fetch_finals(now, api_key):
    """One existing free provider request, only in a candidate's final hour."""
    from .recent_standings_results import _rows
    url=PROVIDER_SOURCE+"?"+urlencode({"season":SEASON,"status":"played"})
    req=Request(url,headers={"X-API-KEY":api_key,"Accept":"application/json"})
    with build_opener(NoRedirect()).open(req,timeout=8) as response:
        if response.geturl()!=url:
            raise ValueError("unexpected_segunda_provider_response")
        raw=response.read(4_000_001)
        if len(raw)>4_000_000:
            raise ValueError("oversized_segunda_provider_response")
    games=[]
    for r in _rows(json.loads(raw)):
        if not isinstance(r,dict):
            raise ValueError("invalid_segunda_provider_result")
        if r.get("date")!=now.date().isoformat() or r.get("status")!="finished":
            continue
        league=r.get("league") or {}
        if (not isinstance(league,dict) or any(v!=LEAGUE for v in (r.get("league_id"),league.get("id")) if v is not None)
                or r.get("season") not in (None,SEASON)):
            raise ValueError("invalid_segunda_provider_identity")
        ids=[]
        for side in ("home","away"):
            nested=r.get(side+"_team") or r.get(side) or {}
            if not isinstance(nested,dict):
                raise ValueError("invalid_segunda_provider_team")
            choices=[v for v in (r.get(side+"_team_id"),nested.get("id")) if v is not None]
            if not choices or len(set(choices))!=1 or not isinstance(choices[0],str):
                raise ValueError("invalid_segunda_provider_team")
            ids.append(choices[0])
        if (not isinstance(r.get("id"),str) or not r["id"] or ids[0]==ids[1]
            or any(type(r.get(k)) is not int or r[k]<0 for k in ("score_home","score_away"))):
            raise ValueError("invalid_segunda_provider_result")
        games.append(dict(id=r["id"],date=r["date"],home_team_id=ids[0],away_team_id=ids[1],
                          score_home=r["score_home"],score_away=r["score_away"],source=PROVIDER_SOURCE))
    if len({g["id"] for g in games})!=len(games):
        raise ValueError("duplicate_segunda_provider_results")
    return games


def same_stats(rows, expected):
    return (len(rows)==len(expected)==22 and {r["team_id"] for r in rows}==set(expected)
            and all(type(r[k]) is int and r[k]==expected[r["team_id"]][k]
                    for r in rows for k in FIELDS))


def add_final(rows, game):
    h,a=game["score_home"],game["score_away"]
    for team,gf,ga in ((game["home_team_id"],h,a),(game["away_team_id"],a,h)):
        r=rows[team]
        r["played"]+=1
        r["wins"]+=int(gf>ga)
        r["draws"]+=int(gf==ga)
        r["losses"]+=int(gf<ga)
        r["points"]+=3*int(gf>ga)+int(gf==ga)
        r["goals_for"]+=gf
        r["goals_against"]+=ga
        r["goal_difference"]+=gf-ga


def prepare(report, registry, archive, scan_matches, now, table_path=TABLE, supplemental=()):
    """Reconcile the dated 209-game baseline and exact archived round finals.

    The archive/cache reconstruction stops yesterday. Same-day finals are
    used only for the current standings, never to rewrite form or history.
    Any started-but-unconfirmed match blocks the live snapshot.
    """
    from .reviewed_league_calendar import ES2
    from experiments.model_validation.chronological import clean_archive
    base=json.loads(table_path.read_text())
    facts=json.loads(ES2.read_text())
    proof=report["spain_d2_reviewed_calendar"]
    current=report["current_standings"]
    local=current["leagues"][LEAGUE]
    if (base["schema"]!="academy-reviewed-segunda-table-v1"
        or (base["league_id"],base["season"],base["division"],base["matches"],base["completed_round"])!=(LEAGUE,SEASON,2,209,19)
        or base["table_source"]!=TABLE_SOURCE or base["rules_source"]!=RULES_SOURCE
        or not timestamp(base["as_of"])<now
        or (facts["league_id"],facts["season"],facts["round"])!=(LEAGUE,SEASON,20)
        or proof["league_id"]!=LEAGUE or proof["round"]!=20
        or current["status"]!="reconstructed" or not fresh(current["as_of"],now)
        or timestamp(current["as_of"]).date()!=now.date()
        or (local["season"],local["division"])!=(SEASON,2)):
        raise ValueError("segunda_inputs_not_current")
    original={r["team_id"]:dict(r) for r in base["standings"]}
    if len(original)!=len(base["standings"]) or len(original)!=22 or any(r["played"]!=19 for r in original.values()):
        raise ValueError("invalid_segunda_baseline")
    expected={i:dict(r) for i,r in original.items()}
    yesterday={i:dict(r) for i,r in original.items()}
    games=facts["fixtures"]
    if len(games)!=11 or len({f["match_id"] for f in games})!=11:
        raise ValueError("invalid_segunda_round")
    raw=list(archive.values()) if isinstance(archive,dict) else archive
    groups,_=clean_archive(raw,now.date().isoformat())
    by_id={g["id"]:g for g in groups.get((LEAGUE,SEASON),[])}
    first_day=min(timestamp(f["kickoff_datetime_utc"]).date() for f in games).isoformat()
    exact_ids={f["match_id"] for f in games}
    if any(g["date"]>=first_day and g["id"] not in exact_ids for g in by_id.values()):
        raise ValueError("unexpected_segunda_result")
    recent_ids=Counter(g.get("id") for g in raw if isinstance(g,dict) and g.get("id") in exact_ids)
    supplement={g["id"]:g for g in supplemental}
    if (len(supplement)!=len(supplemental) or not set(supplement)<=exact_ids
            or any(g["date"]!=now.date().isoformat() or g.get("source")!=PROVIDER_SOURCE
                or any(type(g[k]) is not int or g[k]<0 for k in ("score_home","score_away"))
                for g in supplement.values())):
        raise ValueError("invalid_segunda_provider_supplement")
    # Never override a conflicting archive score or a malformed archive record.
    for mid,g in supplement.items():
        if mid in by_id:
            if any(g[k]!=by_id[mid][k] for k in ("date","home_team_id","away_team_id","score_home","score_away")):
                raise ValueError("segunda_provider_archive_conflict")
        elif recent_ids[mid]:
            raise ValueError("segunda_provider_archive_conflict")
        else:
            by_id[mid]=g;recent_ids[mid]=1
    fixture_rows=[]; finals=[]; past_count=0; future_ids=set()
    for f in games:
        mid=f["match_id"]; ident=f["research_identity"]; kick=timestamp(f["kickoff_datetime_utc"])
        if (ident["league_id"],ident["season"])!=(LEAGUE,SEASON):
            raise ValueError("segunda_fixture_identity")
        row=dict(match_id=mid,home_team_id=ident["home_team_id"],away_team_id=ident["away_team_id"],
                 kickoff_datetime_utc=kick.isoformat(),round_id="20",source_url=ROUND_SOURCE)
        g=by_id.get(mid)
        if kick<=now:
            if (not g or recent_ids[mid]!=1 or now-kick<timedelta(minutes=90)
                or g["date"]!=kick.date().isoformat()
                or any(g[k]!=ident[k] for k in ("home_team_id","away_team_id"))
                or any(x.get("match_id")==mid and x.get("status")=="not_started" for x in scan_matches if isinstance(x,dict))):
                raise ValueError("segunda_round_final_unconfirmed")
            add_final(expected,g)
            if g["date"]<now.date().isoformat():
                add_final(yesterday,g);past_count+=1
            row.update(status="finished",included_in_standings=True)
            finals.append(dict(match_id=mid,score_home=g["score_home"],score_away=g["score_away"],date=g["date"],source=g.get("source","PitchAPI /leagues archive")))
        else:
            if recent_ids[mid]:
                raise ValueError("segunda_future_archive_conflict")
            reviewed=[v for v in proof["fixtures"] if v["match_id"]==mid and v["status"]=="fixture_verified"]
            checks=[c for c in registry.get("fixture_checks",[]) if c.get("match_id")==mid]
            check_row=dict(match_id=mid,research_identity=ident,division=2,kickoff_datetime_utc=kick.isoformat())
            if (len(reviewed)!=1 or reviewed[0]["research_identity"]!=ident
                or timestamp(reviewed[0]["official_kickoff_datetime_utc"])!=kick
                or len(checks)!=1 or not verified_fixture(check_row,checks[0],now)):
                raise ValueError("segunda_future_fixture_unconfirmed")
            row["status"]="not_started";future_ids.add(mid)
        fixture_rows.append(row)
    if (Counter(t for f in fixture_rows for t in (f["home_team_id"],f["away_team_id"]))!=Counter(original.keys())
        or proof["counts"]!={"fixture_verified":len(future_ids)}
        or local["matches"]!=209+past_count or not same_stats(local["standings"],yesterday)):
        raise ValueError("segunda_archive_reconciliation_failed")
    return base,expected,fixture_rows,finals


def apply(report,registry,archive,scan_matches,now,fetch,*,fetch_recent=None):
    """Return whether a match-day refresh was attempted (never fall back on failure)."""
    if report.get("status")!="fresh" or not any(
        r.get("research_identity",{}).get("league_id")==LEAGUE
        and (k:=timestamp(r.get("kickoff_datetime_utc"))) is not None
        and k.date()==now.date() and now<k for r in report.get("rows",[])):
        return False
    # Always report the reason; never manufacture a current source timestamp.
    info=dict(status="match_day_refresh_unverified",new_api_calls=0,public_table_requests=0,
              table_source=TABLE_SOURCE)
    report["spain_d2_stake_context"]=info
    try:
        try:
            base,expected,fixtures,finals=prepare(report,registry,archive,scan_matches,now)
        except ValueError as exc:
            if str(exc)!="segunda_round_final_unconfirmed" or fetch_recent is None:
                raise
            from .reviewed_league_calendar import ES2
            facts=json.loads(ES2.read_text())["fixtures"]
            started=[timestamp(f["kickoff_datetime_utc"]) for f in facts
                     if timestamp(f["kickoff_datetime_utc"])<=now]
            final_hour=any(r.get("research_identity",{}).get("league_id")==LEAGUE
                and r.get("structural_admission") is True
                and (kick:=timestamp(r.get("kickoff_datetime_utc"))) is not None
                and timedelta(minutes=10)<=kick-now<=timedelta(minutes=60)
                for r in report.get("rows",[]))
            # No paid service and at most one call per eligible scan. Do not
            # fetch while an earlier match is likely still in progress.
            if not final_hour or not started or any(now-k<timedelta(minutes=105) for k in started):
                raise
            info["new_api_calls"]=1
            base,expected,fixtures,finals=prepare(report,registry,archive,scan_matches,now,
                                                supplemental=fetch_recent(now))
        if not any(f["status"]=="not_started" for f in fixtures):
            raise ValueError("segunda_round_complete")
        info["public_table_requests"]=1
        rows=parse_table(fetch(now),base["standings"])
        if not same_stats(rows,expected):
            raise ValueError("segunda_live_table_disagreement")
        snapshot=dict(league_id=LEAGUE,season=SEASON,division=2,round_id="20",
            as_of=now.isoformat(),verified=True,completed_match_reconciled=True,calendar_mode="complete_round",
            table_source=TABLE_SOURCE,calendar_source=ROUND_SOURCE,rules_source=base["rules_source"],
            rules_basis=RULES_BASIS,rules_articles=base["rules_articles"],reserve_sources=base["reserve_sources"],
            standings=rows,fixtures=fixtures,boundaries=boundaries(),archive_as_of=report["current_standings"]["as_of"],
            matched_clubs=22,matched_fixtures=11,completed_round_finals=finals,
            timestamp_basis="fresh_direct_observation_at_run_start_reconciled_not_publisher_timestamp")
        if not valid_rules(snapshot,now):
            raise ValueError("segunda_rules_unverified")
        if any(s.get("league_id")==LEAGUE and s.get("season")==SEASON for s in registry.get("snapshots",[])):
            raise ValueError("segunda_existing_snapshot_conflict")
        registry.setdefault("snapshots",[]).append(snapshot)
        info.update(status="verified",matched_clubs=22,matched_fixtures=11,as_of=snapshot["as_of"],
            rules_source=RULES_SOURCE,boundaries=boundaries(),completed_round_finals=finals,
            timestamp_basis=snapshot["timestamp_basis"],
            expires_at=min(now+timedelta(hours=24),*(timestamp(f["kickoff_datetime_utc"]) for f in fixtures
                       if f["status"]=="not_started")).isoformat())
    except (OSError,URLError,TimeoutError,ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
        # Keep errors bounded and avoid exposing arbitrary response contents.
        reason=str(exc)
        info["reason"]=reason if re.fullmatch(r"(?:segunda_|invalid_segunda_|unrecognized_segunda_|ambiguous_reviewed_|inconsistent_segunda_|unexpected_segunda_|stale_segunda_|oversized_segunda_)[a-z_]+",reason) else "source_or_input_unavailable"
    return True
