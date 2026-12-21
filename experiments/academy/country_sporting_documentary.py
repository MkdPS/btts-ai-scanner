"""Read-only documentary registries; no eligibility, ranking inference, or production."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
FILES = {"ES": "spain", "IT": "italy", "FR": "france"}
PRIMARY = {"rfef.es", "www.realracingclub.es", "www.cdleganes.com",
           "www.laliga.com", "www.realmadrid.com", "assets.realmadrid.com",
           "www.figc.it", "files.figc.it", "www.legab.it", "www.legaseriea.it",
           "img.legaseriea.it", "images.legaseriea.it", "d5rzfs5ck83rq.cloudfront.net",
           "www.lfp.fr", "www.sta.lfp.fr", "ligue1.com"}
SECONDARY = {"www.lequipe.fr", "www.transfermarkt.com", "www.sportsmole.co.uk", "www.rsssf.org"}
FIELDS = ("played", "wins", "draws", "losses", "goals_for", "goals_against", "points")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_ok(url, hosts):
    u = urlparse(url)
    return u.scheme == "https" and u.hostname in hosts and not u.username and not u.password


def count(country, year, division):
    if country == "ES":
        return 20 if division == 1 else 22
    if country == "IT":
        return 20
    return 18 if (division == 1 and year >= 2023) or (division == 2 and year >= 2024) else 20


def row_ok(row, expected, source):
    require(set(row) <= {"rank", "club", *FIELDS, "points_adjustment",
                        "season_start", "division", "group", "source_url", "source_type"},
            "unexpected row field; no qualitative labels")
    require(isinstance(row["club"], str) and row["club"].strip()
            and type(row["rank"]) is int and row["rank"] > 0, "identity/rank")
    require(all(type(row[k]) is int and row[k] >= 0 for k in FIELDS), "nonnegative integer")
    require(row["played"] == expected == row["wins"] + row["draws"] + row["losses"],
            "invalid match count")
    adjustment = row.get("points_adjustment")
    delta = row["points"] - 3 * row["wins"] - row["draws"]
    if delta:
        require(adjustment and type(adjustment["value"]) is int and adjustment["value"] == delta
                and adjustment["note"], "undocumented points discrepancy")
        kind = adjustment["source_type"]
        require(kind in ("official", "secondary_unconfirmed_cause") and
                source_ok(adjustment["source_url"], PRIMARY if kind == "official" else SECONDARY)
                and (kind != "secondary_unconfirmed_cause" or adjustment["source_url"] == source),
                "points discrepancy source")
    else:
        require(adjustment is None, "spurious points adjustment")


def summarize(registry):
    require(registry["schema"] == "academy-country-sporting-history-v1"
            and registry["mode"] == "documentary_only"
            and registry["strict_classifications"] == registry["production_selections"] == 0,
            "documentary only")
    c = registry["country"]
    require(c in FILES, "unsupported country")
    day = date.fromisoformat(registry["review_date"])
    years = set(range(day.year - 5, day.year))
    memberships = set()
    tables = set()
    clubs = Counter()
    official = rank_confirmed = adjustments = unclear_adjustments = 0
    for s in registry["seasons"]:
        y, div = s["season_start"], s["division"]
        require(y in years and div in (1, 2) and (y, div) not in tables, "unexpected/duplicate season")
        tables.add((y, div))
        kind = s["source_type"]
        require(kind in ("official_final_table", "secondary_final_table")
                and source_ok(s["source_url"], PRIMARY if kind == "official_final_table" else SECONDARY),
                "source type mismatch")
        if kind == "official_final_table":
            official += 1
        ranked = s.get("official_rank_source")
        if ranked:
            require(kind == "secondary_final_table" and source_ok(ranked["source_url"], PRIMARY)
                    and date(y + 1, 1, 1) <= date.fromisoformat(ranked["document_date"]) <= day,
                    "invalid official rank corroboration")
            rank_confirmed += 1
        n = count(c, y, div)
        rows = s["rows"]
        require([r["rank"] for r in rows] == list(range(1, n + 1)), "incomplete final table")
        for r in rows:
            row_ok(r, 2*(n-1), s["source_url"])
            key = (y, r["club"])
            require(key not in memberships, "duplicated season-club")
            memberships.add(key)
            clubs[r["club"]] += 1
            if r.get("points_adjustment"):
                adjustments += 1
                unclear_adjustments += r["points_adjustment"]["source_type"] == "secondary_unconfirmed_cause"
        require(sum(r["wins"] for r in rows) == sum(r["losses"] for r in rows)
                and sum(r["goals_for"] for r in rows) == sum(r["goals_against"] for r in rows)
                and sum(r["draws"] for r in rows) % 2 == 0
                and all(a["points"] >= b["points"] for a,b in zip(rows, rows[1:])),
                "unbalanced table")
    require(tables == {(y,d) for y in years for d in (1,2)}, "missing top-tier table")
    reserves = registry["reserve_teams"]
    require(len(reserves) == len(set(reserves)) and set(reserves) <= set(clubs), "invalid reserve identity")
    top_two = sum(clubs[n] == len(years) for n in clubs)
    lower = set()
    for r in registry["lower_seasons"]:
        y, club, group = r["season_start"], r["club"], r["group"]
        require(c == "ES" and y in years and club in clubs and r["division"] == 3 and group in (1,2)
                and r["rank"] <= 20 and (y, club) not in memberships
                and (y, club) not in lower and r["source_type"] == "official_final_table_excerpt"
                and source_ok(r["source_url"], {"rfef.es"}), "invalid supplemental evidence")
        row_ok(r, 38, r["source_url"])
        lower.add((y, club))
        clubs[club] += 1
    for item in registry["source_notes"] + registry["finance_source_notes"] + registry["promotion_rules"] + registry["ambition"]:
        urls = item.get("source_urls") or [item.get("source_url")]
        require(item["note"] and all(url and source_ok(url, PRIMARY | SECONDARY) for url in urls),
                "documentary note needs source")
        if "published_date" in item:
            require(date.fromisoformat(item["published_date"]) <= day, "future source")
    for f in registry["finance"]:
        require(f["club"] in clubs and f["metric"] and f["scope"], "invalid finance series")
        require(len(f["seasons"]) == len({s["season_start"] for s in f["seasons"]}), "duplicate finance year")
        for v in f["seasons"]:
            require(v["season_start"] in years and type(v["amount_eur"]) is int and v["amount_eur"] >= 0
                    and source_ok(v["source_url"], PRIMARY), "invalid financial record")
            if "published_date" in v:
                require(date(v["season_start"]+1, 1, 1) <= date.fromisoformat(v["published_date"]) <= day,
                        "misdated financial statement")
            if "report_year" in v:
                require(v["season_start"]+1 <= v["report_year"] <= day.year, "misdated finance year")
    return dict(country=c,tables=len(tables),official_full_tables=official,
                official_rank_points_corroborated=rank_confirmed,
                club_seasons=len(memberships),lower_seasons=len(lower),clubs=len(clubs),
                reserve_teams=len(reserves),complete_top_two_histories=top_two,
                complete_division_histories=sum(n == len(years) for n in clubs.values()),
                unresolved_club_seasons=sum(len(years)-n for n in clubs.values()),
                point_adjustments=adjustments,unconfirmed_adjustment_causes=unclear_adjustments,
                strict_classifications=0,production_selections=0)


def load_registry(country):
    return json.loads((ROOT / (FILES[country] + "_sporting_history.json")).read_text(encoding="utf-8"))


if __name__ == "__main__":
    for country in FILES:
        print(json.dumps(summarize(load_registry(country)), ensure_ascii=False))
