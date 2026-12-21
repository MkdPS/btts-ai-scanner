"""Read-only documentary registries; no eligibility, ranking inference, or production."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
FILES = {"ES": "spain", "IT": "italy", "FR": "france",
         "PT": "portugal", "BE": "belgium", "NL": "netherlands",
         "AT": "austria", "CH": "switzerland", "SC": "scotland"}
PRIMARY = {"rfef.es", "www.realracingclub.es", "www.cdleganes.com",
           "www.laliga.com", "www.realmadrid.com", "assets.realmadrid.com",
           "www.figc.it", "files.figc.it", "www.legab.it", "www.legaseriea.it",
           "img.legaseriea.it", "images.legaseriea.it", "d5rzfs5ck83rq.cloudfront.net",
           "www.lfp.fr", "www.sta.lfp.fr", "ligue1.com",
           "www.ligaportugal.pt", "www.krcgenk.be", "www.as-eupen.be",
           "www.proleague.be", "www.knvb.nl", "www.ajax.nl",
           "media.slbenfica.pt", "www.slbenfica.pt", "www.lierse.com", "www.clubbrugge.be",
           "www.bundesliga.at", "cdn.bundesliga.at", "www.2liga.at", "www.lask.at",
           "sfl.ch", "report.sfl.ch", "www.tas-cas.org", "spfl.co.uk",
           "clublogin.spfl.co.uk", "cdn.celticfc.com"}
SECONDARY = {"www.lequipe.fr", "www.transfermarkt.com", "www.sportsmole.co.uk", "www.rsssf.org", "rsssf.org",
             "www.topscorersfootball.com", "futebol365.pt"}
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
    if country == "PT":
        return 18
    if country == "NL":
        return 18 if division == 1 else 20
    if country == "BE":
        if division == 1:
            return 18 if year <= 2022 else 16
        return {2021: 8, 2022: 12, 2023: 16, 2024: 15, 2025: 17}[year]
    if country == "AT":
        return 12 if division == 1 else (15 if year == 2025 else 16)
    if country == "CH":
        return 12 if division == 1 and year >= 2023 else 10
    if country == "SC":
        return 12 if division == 1 else 10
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
            dated = ("document_date" in ranked and
                     date(y + 1, 1, 1) <= date.fromisoformat(ranked["document_date"]) <= day)
            dynamic = (c == "PT" and ranked.get("date_status") == "undated_dynamic_archive"
                       and urlparse(ranked["source_url"]).hostname == "www.ligaportugal.pt"
                       and "document_date" not in ranked)
            report_year = (c == "AT" and urlparse(ranked["source_url"]).hostname == "cdn.bundesliga.at"
                           and type(ranked.get("report_year")) is int
                           and y + 1 <= ranked["report_year"] <= day.year
                           and ranked.get("note"))
            require(kind == "secondary_final_table" and source_ok(ranked["source_url"], PRIMARY)
                    and (dated or dynamic or report_year), "invalid official rank corroboration")
            rank_confirmed += 1
        n = count(c, y, div)
        rows = s["rows"]
        if c in ("BE", "PT", "NL"):
            stage = "regular_stage" if c == "BE" and (div == 1 or y == 2022) else "regular_season"
            require(s.get("stage") == stage, "wrong competition stage")
        if c in ("AT", "CH", "SC"):
            stage = "regular_stage" if div == 1 and (c != "CH" or y >= 2023) else "regular_season"
            require(s.get("stage") == stage, "wrong competition stage")
        expected = 4*(n-1) if c == "BE" and div == 2 and y == 2021 else 2*(n-1)
        if c in ("CH", "SC"):
            expected = 33 if n == 12 else 36
        # Administrative relegation is independent of the sporting points total.
        # Allow only the specific documented AT D2 tails, not arbitrary inversions.
        documented_tails = {
            (2021, 2): ["FC Juniors Oberösterreich", "FC Wacker Innsbruck"],
            (2023, 2): ["DSV Leoben", "FC Dornbirn 1913"],
            (2025, 2): ["SK Austria Klagenfurt"],
        }
        tail = s.get("administrative_tail", [])
        require(tail == (documented_tails.get((y, div), []) if c == "AT" else []),
                "unexpected administrative rank exception")
        if tail:
            require((kind == "official_final_table" or ranked)
                    and [r["club"] for r in rows[-len(tail):]] == tail,
                    "administrative rank not corroborated")
        ordered = rows[:-len(tail)] if tail else rows
        require([r["rank"] for r in rows] == list(range(1, n + 1)), "incomplete final table")
        for r in rows:
            row_ok(r, expected, s["source_url"])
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
                and all(a["points"] >= b["points"] for a,b in zip(ordered, ordered[1:])),
                "unbalanced table")
    require(tables == {(y,d) for y in years for d in (1,2)}, "missing top-tier table")
    withdrawals = registry.get("withdrawals", [])
    require(len(withdrawals) == (1 if c in ("BE", "AT") else 0), "unexpected withdrawal")
    for w in withdrawals:
        excluded = {"BE": (2024, 2, "Deinze"), "AT": (2025, 2, "SV Stripfing/Weiden")}
        require((w["season_start"], w["division"], w["club"]) == excluded.get(c)
                and (w["season_start"], w["club"]) not in memberships and w["club"] in clubs
                and source_ok(w["source_url"], PRIMARY) and w["note"]
                and date(w["season_start"], 7, 1) <= date.fromisoformat(w["published_date"]) <= day,
                "invalid excluded club")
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
        currency = f.get("currency", "EUR")
        require(currency == "EUR" or (c == "SC" and currency == "GBP"), "invalid finance currency")
        amount_key = "amount_eur" if currency == "EUR" else "amount_gbp"
        other_amount = "amount_gbp" if currency == "EUR" else "amount_eur"
        for v in f["seasons"]:
            require(v["season_start"] in years and type(v.get(amount_key)) is int
                    and v[amount_key] >= 0 and other_amount not in v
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
