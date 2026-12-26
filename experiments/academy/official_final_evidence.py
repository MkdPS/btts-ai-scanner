"""Separate official overall standings from regular-stage documentary evidence."""
import json
from datetime import date
from urllib.parse import urlparse

SWISS_ARCHIVE = "docs/switzerland-official-finals-2026-12-26.json"
SWISS_2016_PDF = ("https://assets-eu-01.kc-usercontent.com/3668e732-8a21-0181-1c69-be073a63937a/"
                  "c185ba87-2275-4923-a201-cd4e43855964/Rapport_Annuel_SFL_2016-17_FR.pdf#page=23")


def load(root):
    path = root / SWISS_ARCHIVE
    return json.loads(path.read_text()) if path.exists() else {}


def valid_table(table, archived_rosters):
    y = table.get("season_start")
    if type(y) is not int or not 2016 <= y <= 2025 or table.get("stage") != "overall_final":
        return False
    url = table.get("source_url")
    if not isinstance(url,str):
        return False
    try:
        p = urlparse(url)
        source = (url == SWISS_2016_PDF if y == 2016 else
                  p.scheme == "https" and p.netloc == "report.sfl.ch" and
                  p.path.startswith(f"/report/sportlicher-rueckblick/{y}-{str(y+1)[-2:]}/"))
    except ValueError:
        return False
    rows = table.get("rows",[])
    n = 10 if y < 2023 else 12
    if not source or not isinstance(rows,list) or len(rows) != n:
        return False
    if any(not isinstance(r,dict) or type(r.get("rank")) is not int or
           not isinstance(r.get("club"),str) or not r["club"].strip() for r in rows):
        return False
    roster = {r["club"] for r in rows}
    return (len(roster) == n and {r["rank"] for r in rows} == set(range(1,n+1))
            and (y not in archived_rosters or roster == archived_rosters[y]))


def for_club(archive, country, division, exact_names, first_year, cutoff, historical_tables):
    if (country,division)!=(archive.get("country"),archive.get("division")) or (country,division)!=("CH",1):
        return []
    reviewed = archive.get("review_date")
    try:
        if date.fromisoformat(reviewed).isoformat()!=reviewed or reviewed>cutoff:
            return []
    except (TypeError,ValueError):
        return []
    if archive.get("schema")!="academy-official-final-ranks-v1":
        return []
    rosters = {t["season_start"]:{r["club"] for r in t["rows"]} for _,_,t in historical_tables
               if t.get("season_start") in range(2021,2026) and t.get("rows")}
    tables = archive.get("seasons",[])
    result=[]
    for table in tables:
        if not valid_table(table,rosters):
            continue
        y=table["season_start"]
        if not first_year-10<=y<first_year or sum(t.get("season_start")==y for t in tables)!=1:
            continue
        rows=[r for r in table["rows"] if r["club"] in exact_names]
        if len(rows)==1:
            result.append(dict(season=y,stage="overall_final",rank=rows[0]["rank"],
                               club=rows[0]["club"],source_url=table["source_url"],
                               reviewed_date=reviewed,archive=SWISS_ARCHIVE))
    return sorted(result,key=lambda r:r["season"])


def recurrence(rows, years):
    expected=set(years)
    selected=[r for r in rows if r["season"] in expected]
    if len(selected)!=len(expected) or {r["season"] for r in selected}!=expected:
        return None
    return dict(stage="overall_final",seasons=sorted(expected),titles=sum(r["rank"]==1 for r in selected),
                top_two=sum(r["rank"]<=2 for r in selected),top_three=sum(r["rank"]<=3 for r in selected),
                top_four=sum(r["rank"]<=4 for r in selected))
