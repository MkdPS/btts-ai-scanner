"""Season-page totals and explicitly dated Transfermarkt observations.

Accept a comparative rank only when the entire historical membership matches
a separately archived sporting table. Never treat a season_id page or its
retrieval date as a historical effective date. Documentary evidence only.
"""
import json
from collections import Counter
from datetime import date
from math import isfinite
from pathlib import Path
from urllib.parse import urlparse, parse_qs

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
PT_ALIASES = {
    "Benfica Lissabon":"SL Benfica", "Sporting Lissabon":"Sporting CP",
    "Vitória Guimarães SC":"Vitória SC", "GD Estoril Praia":"Estoril Praia",
    "CD Santa Clara":"Santa Clara", "Portimonense SAD":"Portimonense",
    "B SAD (2018-2024)":"BSAD", "CS Marítimo":"Marítimo",
    "CF Estrela Amadora":"Estrela Amadora", "Avs Futebol":"AVS Futebol SAD",
}
CH_ALIASES = {
    "FC Basel 1893":"FC Basel", "BSC Young Boys":"BSC Young Boys Bern",
    "FC Bâle 1893":"FC Basel", "FC Saint-Gall 1879":"FC Sankt Gallen",
    "FC Lucerne":"FC Luzern", "FC Stade-Lausanne-Ouchy":"FC Stade Lausanne-Ouchy",
    "FC St. Gallen 1879":"FC Sankt Gallen", "Grasshopper Club Zurich":"Grasshopper Club Zürich",
}
EN_ALIASES = {
    "FC Liverpool":"Liverpool", "Liverpool FC":"Liverpool", "Chelsea FC":"Chelsea",
    "Arsenal FC":"Arsenal", "Everton FC":"Everton", "FC Southampton":"Southampton",
    "FC Brentford":"Brentford", "Brentford FC":"Brentford", "FC Watford":"Watford",
    "Burnley FC":"Burnley", "FC Fulham":"Fulham", "Fulham FC":"Fulham",
    "AFC Sunderland":"Sunderland",
}
CONFIG = {("EN",1): ("GB1","england_sporting_history.json",EN_ALIASES),
          ("BE", 1): ("BE1", "belgium_sporting_history.json", BE_ALIASES),
          ("PT", 1): ("PO1", "portugal_sporting_history.json", PT_ALIASES),
          ("CH", 1): ("C1", "switzerland_sporting_history.json", CH_ALIASES)}
SUPPLEMENTAL_COMPETITIONS = {("CH",1): ("C2","Super League"), ("PT",1): ("PO2","Liga Portugal")}
HOSTS = {"www.transfermarkt.com", "transfermarkt.com", "www.transfermarkt.fr",
         "www.transfermarkt.de", "www.transfermarkt.be", "www.transfermarkt.ch"}


def parse_date(v):
    try:
        return date.fromisoformat(v)
    except (ValueError, TypeError):
        return None


def canonical(name, aliases):
    return aliases.get(name, name)


def source_matches(url, code, year, effective=None):
    try:
        p = urlparse(url)
        s = p.path.strip("/").split("/")
        if p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password:
            return False
        query = parse_qs(p.query, keep_blank_values=True)
        if effective:
            return (s[1:6] == ["marktwerteverein","wettbewerb",code,"stichtag",effective]
                    and "saison_id" not in query)
        # Exact season selector in either supported URL form, never a conflicting
        # path/query pair or multiple query season parameters.
        if s[1:6] == ["startseite","wettbewerb",code,"saison_id",str(year)]:
            return "saison_id" not in query or query["saison_id"] == [str(year)]
        return (s[1:] in (["startseite","wettbewerb",code], ["startseite","wettbewerb",code,"plus"])
                and query.get("saison_id") == [str(year)])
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
    counts = Counter((b.get("season_start"),b.get("effective_date")) for b in dataset["observations"])
    for block in dataset["observations"]:
        year = block.get("season_start")
        rows = block.get("rows")
        effective = block.get("effective_date")
        kind = block.get("source_kind")
        stamp = parse_date(effective)
        dated = kind == "dated_market_value"
        valid_kind = ((kind == "season_page_total_market_value" and effective is None) or
                      (dated and stamp is not None and type(year) is int
                       and date(year,7,1) <= stamp < date(year+1,7,1)
                       and stamp <= parse_date(dataset["review_date"])))
        if (type(year) is not int or counts[year,effective] != 1
            or not valid_kind
            or not source_matches(block.get("source_url"), code, year, effective)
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
        historic_set = set(historical)
        raw_values = dict(values)
        row_sources = {club:block["source_url"] for club in values}
        supplements = block.get("supplemental_rows",[])
        # Reconstruct only from dated detailed tables specifying the historical
        # league and exact effective date, with an independent complete roster.
        # This is evidence collection, not adding the second division to scope.
        if supplements:
            if (not dated or key not in SUPPLEMENTAL_COMPETITIONS
                or len(historical)<2 or len(historic_set)!=len(historical)
                or block.get("source_access")!="direct_browser_visible_dated_table"):
                raise ValueError("Invalid supplemental dated comparison")
            alternate_code,historic_league=SUPPLEMENTAL_COMPETITIONS[key]
            for r in supplements:
                name=canonical(r.get("club"),aliases)
                val=r.get("eur_m")
                url=r.get("source_url")
                if (name not in historic_set or name in values or
                    type(val) not in (int,float) or not isfinite(val) or val<=0 or
                    r.get("effective_date")!=effective or r.get("league_at_date")!=historic_league or
                    r.get("source_access")!="direct_browser_visible_detailed_dated_table" or
                    not source_matches(url,alternate_code,year,effective) or
                    urlparse(url).path.rstrip("/").split("/")[-2:]!=["plus","1"]):
                    raise ValueError("Invalid, duplicate or wrong-division supplemental observation")
                values[name]=val
                row_sources[name]=url
            # Explicitly drop only nonmembers identified by independent sporting archive.
            values={club:val for club,val in values.items() if club in historic_set}
        roster_match = (len(historical) >= 2 and len(historic_set) == len(historical)
                        and historic_set == set(values))
        ranked = []
        for club,value in values.items():
            above = sum(v > value for v in values.values())
            equal = sum(v == value for v in values.values())
            ranked.append({"club":club, "eur_m":value, "row_source_url":row_sources[club],
                "rank_min":above+1 if roster_match else None,
                "rank_max":above+equal if roster_match else None})
        out.append({"country":key[0],"division":key[1],"season_start":year,
                    "source_url":block["source_url"],"source_access":block.get("source_access"),
                    "review_date":max(dataset["review_date"], sporting["review_date"]),
                    "effective_date":effective,"source_kind":kind,"historical_roster_matches_archive":roster_match,
                    "sporting_roster_source":tables[0]["source_url"] if len(tables)==1 else None,
                    "market_clubs":len(values),"sporting_clubs":len(historical),
                    "missing_clubs":sorted(historic_set-set(values)),
                    "raw_missing_clubs":sorted(historic_set-set(raw_values)),
                    "raw_extra_clubs":sorted(set(raw_values)-historic_set),
                    "reconstructed_from_supplements":bool(supplements),
                    "prior_source_roster_conflict": bool(block.get("previous_indexed_observation") and
                        {canonical(pair[0],aliases) for pair in block["previous_indexed_observation"]["rows"]} != set(raw_values)),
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
    keys=[(r["country"],r["division"],r["season_start"],r["effective_date"]) for r in output]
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
                review_date=t["review_date"],effective_date=t["effective_date"],source_kind=t["source_kind"],
                source_access=t["source_access"],
                historical_roster_matches_archive=t["historical_roster_matches_archive"],
                comparison_clubs=t["market_clubs"],
                missing_historical_clubs=t["missing_clubs"], extra_non_historical_clubs=t["extra_clubs"],
                prior_source_roster_conflict=t["prior_source_roster_conflict"],
                raw_missing_clubs=t["raw_missing_clubs"],raw_extra_clubs=t["raw_extra_clubs"],
                reconstructed_from_supplements=t["reconstructed_from_supplements"],dated_relative_certified=False))
    return sorted(output,key=lambda r:r["season_start"])
