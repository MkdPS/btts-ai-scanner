"""Season-page market totals, separate from dated Transfermarkt valuations.

Accept a comparative rank only when the entire historical membership matches
a separately archived sporting table. Never treat a season_id page or its
retrieval date as a historical effective date. Documentary evidence only.
"""
import json
from collections import Counter
from datetime import date
from math import isfinite
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "academy-season-market-observations-v1"
# Explicit national source aliases, intentionally not fuzzy matches.
BE_ALIASES = {
    "Club Brugge KV": "Club Brugge", "RSC Anderlecht": "Anderlecht",
    "Royal Antwerp FC": "Royal Antwerp", "Royal Charleroi SC": "Charleroi",
    "KV Oostende (-2024)": "KV Oostende", "Oud-Heverlee Leuven": "OH Leuven",
    "Sint-Truidense VV": "Sint-Truiden", "Beerschot VA": "Beerschot",
    "KVC Westerlo": "Westerlo", "RWD Molenbeek": "RWDM",
}
CONFIG = {("BE", 1): ("BE1", "belgium_sporting_history.json", BE_ALIASES)}
HOSTS = {"www.transfermarkt.com", "transfermarkt.com", "www.transfermarkt.fr",
         "www.transfermarkt.de", "www.transfermarkt.be", "www.transfermarkt.ch"}


def parse_date(v):
    try:
        return date.fromisoformat(v)
    except (ValueError, TypeError):
        return None


def canonical(name, aliases):
    return aliases.get(name, name)


def source_matches(url, code, year):
    try:
        p = urlparse(url)
        s = p.path.strip("/").split("/")
        return (p.scheme == "https" and p.hostname in HOSTS and not p.username and not p.password
                and len(s) >= 6 and s[1:6] == ["startseite","wettbewerb",code,"saison_id",str(year)])
    except (ValueError, TypeError, AttributeError):
        return False


def compare(dataset, sporting):
    key = dataset.get("country"), dataset.get("division")
    if (dataset.get("schema") != SCHEMA or key not in CONFIG
        or dataset.get("currency") != "EUR" or dataset.get("unit") != "million"
        or not parse_date(dataset.get("review_date"))):
        raise ValueError("Invalid season-market dataset")
    code, _, aliases = CONFIG[key]
    if dataset.get("competition_code") != code or sporting.get("country") != key[0]:
        raise ValueError("Competition mismatch")
    if not parse_date(sporting.get("review_date")):
        raise ValueError("Unknown sporting archive review date")
    out = []
    counts = Counter(b.get("season_start") for b in dataset["observations"])
    for block in dataset["observations"]:
        year = block.get("season_start")
        rows = block.get("rows")
        if (type(year) is not int or counts[year] != 1
            or block.get("source_kind") != "season_page_total_market_value"
            or block.get("effective_date") is not None
            or not source_matches(block.get("source_url"), code, year)
            or not isinstance(rows, list)):
            raise ValueError("Invalid or duplicate market comparison season")
        values = {}
        for pair in rows:
            if (not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[0], str)
                or not pair[0].strip() or type(pair[1]) not in (int,float)
                or not isfinite(pair[1]) or pair[1] <= 0):
                raise ValueError("Invalid market observation")
            name = canonical(pair[0], aliases)
            if name in values:
                raise ValueError("Duplicate market club identity")
            values[name] = pair[1]
        tables = [t for t in sporting.get("seasons", []) if t.get("season_start") == year
                  and t.get("division") == key[1]
                  and t.get("stage") in ("regular_stage","regular_season")
                  and t.get("source_type") in ("official_final_table","secondary_final_table")]
        historical = [r.get("club") for r in tables[0]["rows"]] if len(tables) == 1 else []
        roster_match = (len(historical) >= 2 and len(set(historical)) == len(historical)
                        and set(historical) == set(values))
        ranked = []
        for club,value in values.items():
            above = sum(v > value for v in values.values())
            equal = sum(v == value for v in values.values())
            ranked.append({"club":club, "eur_m":value,
                "rank_min":above+1 if roster_match else None,
                "rank_max":above+equal if roster_match else None})
        out.append({"country":key[0],"division":key[1],"season_start":year,
                    "source_url":block["source_url"],"source_access":block.get("source_access"),
                    "review_date":max(dataset["review_date"], sporting["review_date"]),
                    "effective_date":None,"historical_roster_matches_archive":roster_match,
                    "sporting_roster_source":tables[0]["source_url"] if len(tables)==1 else None,
                    "market_clubs":len(values),"sporting_clubs":len(historical),
                    "missing_clubs":sorted(set(historical)-set(values)),
                    "extra_clubs":sorted(set(values)-set(historical)),
                    "rows":ranked,"dated_relative_certified":False})
    return sorted(out, key=lambda x:x["season_start"])


def load(root=ROOT):
    output = []
    for path in sorted((root/"docs").glob("*transfermarkt-season-totals-*.json")):
        data=json.loads(path.read_text())
        key=data.get("country"),data.get("division")
        if key not in CONFIG:
            raise ValueError("Unmapped seasonal comparison competition")
        sporting=json.loads((root/"experiments/academy"/CONFIG[key][1]).read_text())
        output.extend(compare(data,sporting))
    keys=[(r["country"],r["division"],r["season_start"]) for r in output]
    if len(set(keys))!=len(keys):
        raise ValueError("Duplicate seasonal comparison archives")
    return output


def for_club(tables,country,division,names,years,cutoff):
    aliases=CONFIG.get((country,division),(None,None,{}))[2]
    targets={canonical(n,aliases) for n in names}
    output=[]
    for t in tables:
        if ((t["country"],t["division"])!=(country,division)
            or t["season_start"] not in years or t["review_date"]>cutoff):
            continue
        rows=[r for r in t["rows"] if r["club"] in targets]
        if len(rows)==1:
            output.append(dict(rows[0],season_start=t["season_start"],source_url=t["source_url"],
                review_date=t["review_date"],effective_date=None,
                historical_roster_matches_archive=t["historical_roster_matches_archive"],
                comparison_clubs=t["market_clubs"],dated_relative_certified=False))
    return sorted(output,key=lambda r:r["season_start"])
