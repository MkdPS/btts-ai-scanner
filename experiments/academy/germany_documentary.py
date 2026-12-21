"""Germany D1/D2 documentary register; never used to determine eligibility."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

REGISTRY = Path(__file__).with_name("germany_sporting_history.json")
SCHEMA = "academy-germany-sporting-history-v1"
SPORT_HOSTS = {"datencenter.dfb.de", "www.bundesliga.com", "editorial.uefa.com", "www.uefa.com"}
FINANCE_HOSTS = {"fcbayern.com", "aktie.bvb.de"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_ok(url, hosts):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in hosts and not parsed.username


def check_date(value, earliest_year, day):
    if value is not None:
        parsed = date.fromisoformat(value)
        require(earliest_year <= parsed.year and parsed <= day, "misdated or future source")


def summarize(registry):
    require(registry["schema"] == SCHEMA and registry["mode"] == "documentary_only"
            and registry["strict_classifications"] == 0 and registry["production_selections"] == 0,
            "documentary only")
    day = date.fromisoformat(registry["review_date"])
    years = set(range(day.year - 5, day.year))
    tables = {}
    membership = set()
    clubs = Counter()
    for season in registry["seasons"]:
        year, division = season["season_start"], season["division"]
        key = (year, division)
        require(year in years and division in (1, 2) and key not in tables, "unexpected or duplicate table")
        require(season["source_type"] == "official_final_table" and source_ok(season["source_url"], SPORT_HOSTS),
                "official final table required")
        rows = season["rows"]
        require([r["rank"] for r in rows] == list(range(1, 19)), "incomplete final ranks")
        for r in rows:
            club = r["club"]
            require(club and (year, club) not in membership and "structural_level" not in r and "top" not in r,
                    "ambiguous club membership or inferred class")
            membership.add((year, club))
            clubs[club] += 1
            require(all(type(r[k]) is int and r[k] >= 0 for k in ("played", "wins", "draws", "losses",
                    "goals_for", "goals_against", "points")), "invalid count")
            require(r["played"] == 34 == r["wins"] + r["draws"] + r["losses"]
                    and r["points"] == 3 * r["wins"] + r["draws"], "invalid points or match count")
        require(sum(r["wins"] for r in rows) == sum(r["losses"] for r in rows)
                and sum(r["goals_for"] for r in rows) == sum(r["goals_against"] for r in rows)
                and sum(r["draws"] for r in rows) % 2 == 0
                and all(a["points"] >= b["points"] for a, b in zip(rows, rows[1:])),
                "unbalanced or unordered league")
        tables[key] = {r["club"]: r["rank"] for r in rows}
    require(set(tables) == {(y, l) for y in years for l in (1, 2)}, "missing season/division")
    qyears = set()
    rights = other = 0
    for q in registry["qualification"]:
        y = q["season_start"]
        require(y in years and y not in qyears, "duplicate qualification season")
        qyears.add(y)
        require(q["source_urls"] and all(source_ok(u, SPORT_HOSTS) for u in q["source_urls"]),
                "qualification sources missing")
        check_date(q.get("published_date"), y + 1, day)
        rank = tables[y, 1]
        league_rights = q["ucl"] + q["uel"] + q["uecl_playoff"]
        cup_rights = [o["club"] for o in q["other_route"]]
        require(len(set(league_rights + cup_rights)) == len(league_rights + cup_rights)
                and set(league_rights + cup_rights).issubset(rank), "unknown or duplicated qualifier")
        require([rank[n] for n in league_rights] == list(range(1, len(league_rights) + 1)),
                "league and non-league qualification routes mixed")
        require(all(o["route"] in ("domestic_cup", "continental_title")
                    and o["competition"] in ("ucl", "uel", "uecl") for o in q["other_route"]),
                "invalid separate route")
        rights += len(league_rights)
        other += len(cup_rights)
    require(qyears == years, "qualification season missing")
    require(source_ok(registry["promotion_rules"]["source_url"], SPORT_HOSTS), "promotion source required")
    finance_keys = set()
    for dossier in registry["finance"]:
        club, metric = dossier["club"], dossier["metric"]
        require(club in clubs and metric and dossier["scope"] and (club, metric) not in finance_keys, "invalid finance series")
        finance_keys.add((club, metric))
        require([r["season_start"] for r in dossier["seasons"]] == sorted(years), "finance series incomplete")
        for r in dossier["seasons"]:
            require(type(r["amount_eur"]) is int and r["amount_eur"] >= 0 and source_ok(r["source_url"], FINANCE_HOSTS),
                    "invalid accounting evidence")
            for name in ("published_date", "document_date", "announced_publication_date"):
                check_date(r.get(name), r["season_start"] + 1, day)
            if "report_year" in r:
                require(r["season_start"] + 1 <= r["report_year"] <= day.year, "bad report year")
    for a in registry["ambition"]:
        require(a["club"] in clubs and a["season_start"] in years and a["note"]
                and source_ok(a["source_url"], FINANCE_HOSTS), "invalid ambition evidence")
        check_date(a.get("published_date"), a["season_start"], day)
        check_date(a.get("document_date"), a["season_start"], day)
    return dict(tables=len(tables),club_seasons=len(membership),clubs=len(clubs),
                complete_top_two_histories=sum(n == len(years) for n in clubs.values()),
                league_qualification_rights=rights,other_route_rights=other,
                financial_clubs=len({c for c, m in finance_keys}),financial_series=len(finance_keys),
                strict_classifications=0,production_selections=0)


def load_registry():
    return summarize(json.loads(REGISTRY.read_text(encoding="utf-8")))
