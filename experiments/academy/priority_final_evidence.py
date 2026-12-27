"""Reviewed overall ranks for the priority queue, distinct from regular split stages."""
import json
from urllib.parse import urlparse

ARCHIVE = "docs/priority-club-overall-finals-2026-12-27.json"
YEAR_LIST = list(range(2021, 2026))
# Explicit source/identity mapping. No generic inference from a split table.
SPLIT = {
    ("DK", "FC Midtjylland"): ("superstats.dk", "/hold/fcm/alltime", 32),
    ("GR", "PAOK Thessaloniki"): ("www.rsssf.org", "/tablesg/grk{end}.html", None),
    ("IL", "Maccabi Haifa"): ("www.israel.com", "/football/maccabi-haifa", 36),
    ("RO", "FCSB"): ("www.rsssf.org", "/tablesr/roem{end}.html", 40),
    ("SC", "Celtic"): ("fchd.info", "/CELTIC.HTM", 38),
    ("SC", "Rangers"): ("fchd.info", "/RANGERS.HTM", 38),
    ("SC", "Heart of Midlothian"): ("www.fchd.info", "/HEARTS.HTM", 38),
}
SINGLE = {("IT", "Juventus"), ("NL", "Feyenoord"), ("NL", "PSV Eindhoven"),
          ("TR", "Galatasaray"), ("TR", "Fenerbahçe"), ("ZA", "Orlando Pirates")}

def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.exists() else {}

def for_club(archive, country, division, exact_names, first_year, cutoff, historical_tables):
    if (division != 1 or first_year != 2026 or cutoff < "2026-12-27" or
            archive.get("schema") != "academy-priority-club-finals-v1" or
            archive.get("review_date") != "2026-12-27"):
        return []
    matches = [r for r in archive.get("clubs", []) if
               r.get("country") == country and r.get("division") == 1 and r.get("club") in exact_names]
    if len(matches) != 1:
        return []
    club = matches[0]["club"]
    key = country, club
    records = matches[0].get("seasons", [])
    if [r.get("season") for r in records] != YEAR_LIST:
        return []
    output = []
    for r in records:
        y = r["season"]
        tables = [(review, t) for _, review, t in historical_tables
                  if t.get("season_start")==y and t.get("division")==1 and isinstance(review,str) and review<=cutoff]
        if len(tables)!=1:
            return []
        _, t=tables[0]
        table_rows=t.get("rows",[])
        n=len(table_rows)
        found=[a for a in table_rows if a.get("club")==club]
        if (len(found)!=1 or len({a.get("club") for a in table_rows})!=n or
                {a.get("rank") for a in table_rows}!=set(range(1,n+1)) or
                type(r.get("rank")) is not int or not 1<=r["rank"]<=n or
                type(r.get("played")) is not int):
            return []
        try:
            u=urlparse(r.get("source_url"))
            if u.scheme!="https" or u.username or u.password:
                return []
        except (TypeError, ValueError, AttributeError):
            return []
        if key in SPLIT:
            host,path,mp=SPLIT[key]
            if key==("GR","PAOK Thessaloniki"):
                mp=36 if y<2024 else 32
            if key==("RO","FCSB") and y==2025:
                host,path,mp="fbref.com","/en/squads/aed59852/2025-2026/c47/FCSB-Stats-Liga-I",39
            if (r.get("basis")!="independent_overall_post_split" or t.get("stage")!="regular_stage"
                    or u.hostname!=host or u.path!=path.format(end=y+1) or r["played"]!=mp):
                return []
        elif key in SINGLE:
            if (r["rank"],r["played"])!=(found[0]["rank"],found[0]["played"]):
                return []
            if country=="IT":
                if r.get("basis")!="independent_corroboration_of_archived_final" or r["source_url"]!="https://www.statmuse.com/fc/club/juventus-franchise-266/history" or r["played"]!=38:
                    return []
            elif (r.get("basis")!="archived_complete_single_stage" or t.get("stage")!="regular_season"
                  or r["source_url"]!=t.get("source_url") or r["played"]!=2*(n-1)):
                return []
        else:
            return []
        output.append(dict(season=y,stage="overall_final",club=club,rank=r["rank"],source_url=r["source_url"],
                           reviewed_date=archive["review_date"],archive=ARCHIVE,source_access=r["basis"]))
    return output
