"""Read-only documentary registries; no eligibility, ranking inference, or production."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
FILES = {"ES": "spain", "IT": "italy", "FR": "france",
         "PT": "portugal", "BE": "belgium", "NL": "netherlands",
         "AT": "austria", "CH": "switzerland", "SC": "scotland",
         "DK": "denmark", "TR": "turkey", "GR": "greece", "EN": "england"}
PRIMARY = {"www.psv.nl", "www.feyenoord.com", "dam.feyenoord.nl", "cdn.sanity.io", "eredivisie.nl", "rfef.es", "www.realracingclub.es", "www.cdleganes.com",
           "www.laliga.com", "www.realmadrid.com", "assets.realmadrid.com",
           "www.figc.it", "files.figc.it", "www.legab.it", "www.legaseriea.it",
           "img.legaseriea.it", "images.legaseriea.it", "d5rzfs5ck83rq.cloudfront.net",
           "www.lfp.fr", "www.sta.lfp.fr", "ligue1.com",
           "www.ligaportugal.pt", "www.krcgenk.be", "www.as-eupen.be",
           "www.proleague.be", "s3.rusg.brussels", "rusg.brussels", "press.rsca.be", "www.rsca.be", "www.gcz.ch", "www.knvb.nl", "www.ajax.nl", "www.heracles.nl",
           "media.slbenfica.pt", "www.slbenfica.pt", "www.lierse.com", "www.clubbrugge.be",
           "www.bundesliga.at", "cdn.bundesliga.at", "www.2liga.at", "www.lask.at",
           "sfl.ch", "report.sfl.ch", "fclugano.com", "origins-sportlab-payload-s3.origins-digital.com", "www.tas-cas.org", "spfl.co.uk",
           "clublogin.spfl.co.uk", "cdn.celticfc.com",
           "www.dbu.dk", "dbu.dk", "cms.divisionsforeningen.dk", "www.tff.org", "www.sl2.gr",
           "www.fcm.dk", "parken.dk", "aabsport.dk", "www.gskallithea.gr",
           "www.premierleague.com", "www.efl.com", "www.dcfc.co.uk", "www.sportresolutions.com",
           "www.heartsfc.co.uk", "cdn.shopify.com", "images.gc.hibsfcservices.co.uk",
           "find-and-update.company-information.service.gov.uk"}
SECONDARY = {"www.lequipe.fr", "www.transfermarkt.com", "www.sportsmole.co.uk", "www.rsssf.org", "rsssf.org",
             "www.topscorersfootball.com", "futebol365.pt"}
# These media domains may support attributed statements, not primary accounts
# or official tables. Relayed interviews never establish seasonal goals by themselves.
ATTRIBUTED = {"BE": {"www.walfoot.be", "www.voetbalkrant.com"},
              "CH": {"www.rsi.ch", "cleaver.cueu.rsi.ch"}}
STATEMENT_SCOPES = {"season_goal", "recurring_policy", "long_term", "general", "retrospective"}
GOAL_CODES = {"title", "league_europe_ticket", "league_top_three",
              "league_top_six_and_uefa_league_phase", "maintenance", "unspecified"}
FIELDS = ("played", "wins", "draws", "losses", "goals_for", "goals_against", "points")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_ok(url, hosts):
    u = urlparse(url)
    return (u.scheme == "https" and u.hostname in hosts and not u.username and not u.password
            and (u.hostname != "origins-sportlab-payload-s3.origins-digital.com" or u.path.startswith("/sfl/images/"))
            and (u.hostname != "s3.rusg.brussels" or (u.path.startswith("/rusg/") and u.path.endswith(".pdf")))
            and (u.hostname != "cdn.sanity.io" or u.path.startswith("/files/2hlolhb1/production/"))
            and (u.hostname != "cdn.shopify.com" or u.path.startswith("/s/files/1/0705/7352/3240/files/"))
            and (u.hostname != "find-and-update.company-information.service.gov.uk"
                 or u.path.startswith("/company/SC005323/")))


def count(country, year, division):
    if country == "EN":
        return 20 if division == 1 else 24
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
    if country == "DK":
        return 12
    if country == "TR":
        return {2021: (20, 19), 2022: (19, 19), 2023: (20, 18),
                2024: (19, 20), 2025: (18, 20)}[year][division-1]
    if country == "GR":
        return 14 if division == 1 else {2021: 17, 2022: 15, 2023: 12, 2024: 10, 2025: 10}[year]
    return 18 if (division == 1 and year >= 2023) or (division == 2 and year >= 2024) else 20


def row_ok(row, expected, source, *, signed_points=False):
    require(set(row) <= {"rank", "club", *FIELDS, "points_adjustment",
                        "season_start", "division", "group", "source_url", "source_type"},
            "unexpected row field; no qualitative labels")
    require(isinstance(row["club"], str) and row["club"].strip()
            and type(row["rank"]) is int and row["rank"] > 0, "identity/rank")
    require(all(type(row[k]) is int and (row[k] >= 0 or (k == "points" and signed_points))
                for k in FIELDS), "invalid integer")
    require(row["played"] == expected == row["wins"] + row["draws"] + row["losses"],
            "invalid match count")
    adjustment = row.get("points_adjustment")
    delta = row["points"] - 3 * row["wins"] - row["draws"]
    if delta:
        require(adjustment and type(adjustment["value"]) is int and adjustment["value"] == delta
                and adjustment["note"], "undocumented points discrepancy")
        kind = adjustment["source_type"]
        require(adjustment.get("cause_status") in (None, "official_amount_only")
                and (adjustment.get("cause_status") is None or kind == "official"),
                "invalid adjustment cause status")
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
        group = s.get("group")
        require((group in ("North", "South")) if c == "GR" and div == 2 else group is None,
                "invalid competition group")
        key = (y, div, group)
        require(y in years and div in (1, 2) and key not in tables, "unexpected/duplicate season")
        tables.add(key)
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
        if c == "EN":
            primary = {
                (2023, 2): "https://www.efl.com/competitions/efl-championship/2023-24/",
                (2024, 1): "https://www.premierleague.com/en/tables/premier-league/2024-25?round=L_1",
                (2025, 1): "https://www.premierleague.com/en/tables/premier-league?competition=8&season=2025",
                (2025, 2): "https://www.efl.com/news/2026/may/02/ipswich-clinch-premier-league-promotion---championship-final-day/",
            }
            key = (y, div)
            require(s.get("stage") == "regular_season" and
                    (kind, s["source_url"]) == (
                        ("official_final_table", primary[key]) if key in primary else
                        ("secondary_final_table", f"https://www.rsssf.org/tablese/eng{y+1}.html")),
                    "England stage or source mismatch")
            known = {
                (2021, 2): {"Reading": -6, "Derby County": -21},
                (2022, 2): {"Reading": -6, "Wigan Athletic": -6},
                (2023, 1): {"Everton": -8, "Nottingham Forest": -4},
                (2024, 2): {"Sheffield United": -2},
                (2025, 2): {"West Bromwich Albion": -2, "Leicester City": -6, "Sheffield Wednesday": -18},
            }
            require({r["club"]: r["points_adjustment"]["value"] for r in rows
                     if r.get("points_adjustment")} == known.get(key, {})
                    and all(r["points_adjustment"]["source_type"] == "official"
                            for r in rows if r.get("points_adjustment")),
                    "England documented deductions mismatch")
        if c in ("BE", "PT", "NL"):
            stage = "regular_stage" if c == "BE" and (div == 1 or y == 2022) else "regular_season"
            require(s.get("stage") == stage, "wrong competition stage")
        if c in ("AT", "CH", "SC"):
            stage = "regular_stage" if div == 1 and (c != "CH" or y >= 2023) else "regular_season"
            require(s.get("stage") == stage, "wrong competition stage")
        if c in ("DK", "TR", "GR"):
            stage = "regular_stage" if c == "DK" or (c == "GR" and (div == 1 or y >= 2023)) else "regular_season"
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
            row_ok(r, expected, s["source_url"], signed_points=c in ("TR", "GR"))
            key = (y, r["club"])
            require(key not in memberships, "duplicated season-club")
            memberships.add(key)
            clubs[r["club"]] += 1
            if r.get("points_adjustment"):
                adjustments += 1
                unclear_adjustments += (r["points_adjustment"]["source_type"] == "secondary_unconfirmed_cause"
                                       or r["points_adjustment"].get("cause_status") == "official_amount_only")
        # The 2022/23 Turkish D2 has a specific federation-confirmed double 0-3 defeat.
        # Do not relax balance checks for any other table or infer actual goal events.
        double = s.get("double_forfeit")
        if c == "TR" and (y, div) == (2022, 2):
            require(double and double["clubs"] == ["Göztepe", "Altay"]
                    and set(double["clubs"]) <= {r["club"] for r in rows}
                    and double["source_url"] == "https://www.tff.org/default.aspx?ftxtID=39223&pageID=285"
                    and double["published_date"] == "2022-12-09" and double["note"]
                    and kind == "official_final_table", "missing official double forfeit")
        else:
            require(double is None, "unexpected double forfeit")
        require(sum(r["wins"] - r["losses"] for r in rows) == (-2 if double else 0)
                and sum(r["goals_for"] - r["goals_against"] for r in rows) == (-6 if double else 0)
                and sum(r["draws"] for r in rows) % 2 == 0
                and all(a["points"] >= b["points"] for a,b in zip(ordered, ordered[1:])),
                "unbalanced table")
    expected_tables = {(y, d, g) for y in years for d in (1, 2)
                       for g in (("North", "South") if c == "GR" and d == 2 else (None,))}
    require(tables == expected_tables, "missing top-tier table")
    # Post-split DBU tables are cumulative (32 matches), not extra club-seasons.
    # Require exact top/bottom-six membership and balanced ten-match deltas.
    postseason = registry.get("post_split_tables", [])
    known_groups = {(y,1,g) for y in years for g in ("championship","survival")} | {(2025,2,"promotion")}
    require(not postseason or c in ("DK","CH","BE"), "unexpected split supplement")
    if c=="DK":
        require(len(postseason)==len(known_groups) and {(t["season_start"],t["division"],t["group"]) for t in postseason}==known_groups,
                "incomplete Danish final groups")
        for t in postseason:
            y,d,g=t["season_start"],t["division"],t["group"]
            require(t["source_type"]=="official_final_group_table" and source_ok(t["source_url"],{"www.dbu.dk","dbu.dk"}), "split source")
            regular=next(s["rows"] for s in registry["seasons"] if (s["season_start"],s["division"])==(y,d))
            prev={r["club"]:r for r in (regular[6:] if g=="survival" else regular[:6])}
            rows=t["rows"]
            require([r["rank"] for r in rows]==list(range(1,7)) and {r["club"] for r in rows}==set(prev), "invalid split pool membership")
            for r in rows:
                row_ok(r,32,t["source_url"])
                require(all(r[k]>=prev[r["club"]][k] for k in FIELDS), "negative split increments")
            delta={k:sum(r[k]-prev[r["club"]][k] for r in rows) for k in FIELDS}
            require(delta["played"]==60 and delta["wins"]==delta["losses"]
                    and delta["goals_for"]==delta["goals_against"] and delta["draws"]%2==0
                    and all(a["points"]>=b["points"] for a,b in zip(rows,rows[1:])), "unbalanced split group")
    if c in ("CH","BE"):
        groups = ("championship","survival") if c=="CH" else ("championship","europe","survival")
        expected_groups = {(y,1,g) for y in years if y>=2023 for g in groups}
        require(len(postseason)==len(expected_groups) and
                {(t["season_start"],t["division"],t["group"]) for t in postseason}==expected_groups,
                "incomplete Swiss/Belgian final groups")
        for t in postseason:
            y,g=t["season_start"],t["group"]
            host="report.sfl.ch" if c=="CH" else "www.proleague.be"
            half=c=="BE" and g!="survival"
            require(t["source_type"]=="official_final_group_table" and source_ok(t["source_url"],{host})
                    and t["rank_basis"]=="within_group"
                    and t["points_carry"]==("half_rounded_up" if half else "full"), "split source or points carry")
            regular=next(s["rows"] for s in registry["seasons"] if (s["season_start"],s["division"])==(y,1))
            pool=regular[:6] if g=="championship" else regular[6:12] if g=="europe" else regular[6 if c=="CH" else 12:]
            prev={r["club"]:r for r in pool}
            rows=t["rows"]
            expected=38 if c=="CH" else 40 if half else 36
            require([r["rank"] for r in rows]==list(range(1,len(pool)+1))
                    and {r["club"] for r in rows}==set(prev), "invalid split pool membership")
            for r in rows:
                # Official Belgian playoffs carry half the regular-stage points;
                # cumulative wins and draws are not the published playoff points.
                p=prev[r["club"]]
                row_ok(dict(r,points=3*r["wins"]+r["draws"]),expected,t["source_url"])
                require(all(r[k]>=p[k] for k in FIELDS if k!="points"), "negative split increments")
                carry=(p["points"]+1)//2 if half else p["points"]
                require(type(r["points"]) is int and r["points"]==carry+3*(r["wins"]-p["wins"])+r["draws"]-p["draws"],
                        "incorrect split points carry")
            delta={k:sum(r[k]-prev[r["club"]][k] for r in rows) for k in FIELDS}
            require(delta["played"]==len(pool)*(expected-pool[0]["played"])
                    and delta["wins"]==delta["losses"]
                    and delta["goals_for"]==delta["goals_against"] and delta["draws"]%2==0
                    and all(a["points"]>=b["points"] for a,b in zip(rows,rows[1:])), "unbalanced split group")
    withdrawals = registry.get("withdrawals", [])
    require(len(withdrawals) == (1 if c in ("BE", "AT", "TR") else 0), "unexpected withdrawal")
    for w in withdrawals:
        excluded = {"BE": (2024, 2, "Deinze"), "AT": (2025, 2, "SV Stripfing/Weiden"),
                    "TR": (2023, 2, "Yeni Malatyaspor")}
        require((w["season_start"], w["division"], w["club"]) == excluded.get(c)
                and (w["season_start"], w["club"]) not in memberships and w["club"] in clubs
                and source_ok(w["source_url"], PRIMARY) and w["note"]
                and date(w["season_start"], 7, 1) <= date.fromisoformat(w["published_date"]) <= day,
                "invalid excluded club")
    reserves = registry["reserve_teams"]
    require(len(reserves) == len(set(reserves)) and set(reserves) <= set(clubs), "invalid reserve identity")
    top_two = sum(clubs[n] == len(years) for n in clubs)
    # League-hosted media kits are editorial third-party data, not official
    # full tables; count independently corroborated individual rows separately.
    media_rows = set()
    for evidence in registry.get("published_media_kit_rows", []):
        key = (evidence["season_start"], evidence["division"], evidence["club"])
        y, div, club = key
        require(c == "PT" and div == 1 and key not in media_rows
                and evidence["source_type"] == "league_hosted_third_party_media_kit"
                and source_ok(evidence["source_url"], {"www.ligaportugal.pt"})
                and urlparse(evidence["source_url"]).path.startswith("/backoffice/assets/")
                and urlparse(evidence["source_url"]).path.endswith(".pdf"),
                "invalid published media-kit row")
        matching = [r for s in registry["seasons"] if (s["season_start"],s["division"]) == (y,div)
                    for r in s["rows"] if r["club"] == club]
        require(len(matching) == 1 and all(type(evidence.get(f)) is int and evidence[f] == matching[0][f]
                for f in ("rank", "played", "wins", "draws", "losses", "goals_for", "goals_against")),
                "media-kit row contradicts registry")
        media_rows.add(key)
    official_club_facts = set()
    for e in registry.get("official_club_season_facts", []):
        key = (e["season_start"], e["division"], e["club"])
        y, div, club = key
        require(c == "NL" and div == 1 and key not in official_club_facts
                and e["source_type"] == "official_club_publication"
                and source_ok(e["source_url"], {"www.psv.nl", "www.feyenoord.com"}),
                "invalid official club season evidence")
        matches = [r for s in registry["seasons"] if (s["season_start"],s["division"]) == (y,div)
                   for r in s["rows"] if r["club"] == club]
        facts = e["facts"]
        require(len(matches)==1 and "rank" in facts and set(facts) <= {"rank", *FIELDS}
                and all(type(v) is int and v == matches[0][f] for f,v in facts.items()),
                "official club fact contradicts registry")
        official_club_facts.add(key)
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
    statements = set()
    for item in registry["ambition"]:
        if "statement_type" not in item:
            continue
        key = (item["club"], item["season_start"], item["source_url"])
        y = item["season_start"]
        kind = item["statement_type"]
        require(c in ATTRIBUTED and item["club"] in clubs and key not in statements
                and type(y) is int and y in years | {day.year}
                and kind in ("club_statement", "direct_media_statement", "relayed_media_statement")
                and item["statement_scope"] in STATEMENT_SCOPES
                and item["goal_code"] in GOAL_CODES
                and item["speaker"] and item["note"]
                and date(y,1,1) <= date.fromisoformat(item["published_date"])
                <= min(day,date(y+1,6,30))
                and source_ok(item["source_url"], PRIMARY if kind=="club_statement" else ATTRIBUTED[c])
                and (kind!="relayed_media_statement" or item["statement_scope"]!="season_goal"),
                "invalid attributed ambition statement")
        require(item["statement_scope"]!="season_goal" or item["goal_code"]!="unspecified",
                "unspecified seasonal goal")
        statements.add(key)
    for item in registry["source_notes"] + registry["finance_source_notes"] + registry["promotion_rules"] + [
            a for a in registry["ambition"] if "statement_type" not in a]:
        urls = item.get("source_urls") or [item.get("source_url")]
        require(item["note"] and all(url and source_ok(url, PRIMARY | SECONDARY) for url in urls),
                "documentary note needs source")
        if "published_date" in item:
            require(date.fromisoformat(item["published_date"]) <= day, "future source")
    for f in registry["finance"]:
        require(f["club"] in clubs and f["metric"] and f["scope"], "invalid finance series")
        currency = f.get("currency", "EUR")
        require(currency == "EUR" or (c == "SC" and currency == "GBP")
                or (c == "DK" and currency == "DKK") or (c == "CH" and currency == "CHF"), "invalid finance currency")
        calendar = f.get("period_basis") == "calendar_year"
        sporting_fiscal = f.get("period_basis") == "sporting_fiscal_year"
        swiss_fiscal = f.get("period_basis") == "reported_fiscal_year"
        require(f.get("period_basis") in (None, "calendar_year", "sporting_fiscal_year", "reported_fiscal_year")
                and (currency == "CHF") == swiss_fiscal
                and (not swiss_fiscal or f.get("closing_date_status")=="30_june_or_31_december_not_club_specific")
                and (currency == "DKK") == (calendar or sporting_fiscal)
                and (not sporting_fiscal or (c=="DK" and f["club"]=="FC Midtjylland")), "finance period basis")
        year_key = "fiscal_year" if calendar or swiss_fiscal else "season_start"
        require(len(f["seasons"]) == len({s[year_key] for s in f["seasons"]}), "duplicate finance year")
        amount_key = "amount_" + currency.lower()
        other_amounts = {"amount_eur", "amount_gbp", "amount_dkk", "amount_chf"} - {amount_key}
        for v in f["seasons"]:
            require(v[year_key] in years and type(v.get(amount_key)) is int
                    and v[amount_key] >= 0 and not other_amounts.intersection(v)
                    and (not (calendar or swiss_fiscal) or "season_start" not in v)
                    and source_ok(v["source_url"], PRIMARY), "invalid financial record")
            if swiss_fiscal:
                require(v.get("precision_chf")==1000 and v[amount_key]%1000==0
                        and v.get("report_year")==v[year_key]+1
                        and urlparse(v["source_url"]).hostname=="origins-sportlab-payload-s3.origins-digital.com",
                        "incorrect Swiss licensing financial record")
            if sporting_fiscal:
                require(v.get("period_months")== (13 if v[year_key]==2023 else 12), "incorrect FCM fiscal duration")
            if "published_date" in v:
                require(date(v[year_key]+1, 1, 1) <= date.fromisoformat(v["published_date"]) <= day,
                        "misdated financial statement")
            if "report_year" in v:
                require(v[year_key]+1 <= v["report_year"] <= day.year, "misdated finance year")
    projections = set()
    for v in registry.get("financial_projections", []):
        key = (v["club"], v["season_start"], v["kind"], v["metric"])
        y = v["season_start"]
        currency = v.get("currency","EUR")
        amount_key, precision_key = "amount_"+currency.lower(), "precision_"+currency.lower()
        attributed_budget = (c=="CH" and v["club"]=="FC Lugano"
                             and v["kind"]=="budget"
                             and v["metric"]=="reported_club_budget_excluding_uefa_premiums")
        require(currency=="EUR" or (c=="DK" and currency=="DKK")
                or (attributed_budget and currency=="CHF"), "projection currency")
        if attributed_budget:
            require(currency=="CHF" and v.get("statement_type")=="direct_media_statement"
                    and v.get("speaker") and source_ok(v["source_url"], ATTRIBUTED["CH"]),
                    "unverified attributed CHF budget")
        require(not ({"amount_eur","amount_dkk","amount_gbp","amount_chf"}-{amount_key}).intersection(v), "mixed projection currency")
        require(key not in projections and v["club"] in clubs and type(y) is int
                and y in years | {day.year}
                and v["kind"] in ("budget", "forecast")
                and (v["metric"] in ("turnover", "reported_costs", "profit_before_tax") or attributed_budget)
                and type(v[amount_key]) is int and v[amount_key] >= 0
                and type(v[precision_key]) is int and v[precision_key] > 0
                and v["scope"] and (attributed_budget or source_ok(v["source_url"], PRIMARY))
                and date(y, 1, 1) <= date.fromisoformat(v["published_date"])
                <= min(day, date(y+1, 6, 30)), "invalid financial projection")
        projections.add(key)
    return dict(country=c,tables=len(tables),official_full_tables=official,
                official_post_split_tables=len(postseason),post_split_rows=sum(len(t["rows"]) for t in postseason),
                official_rank_points_corroborated=rank_confirmed,
                published_media_kit_rows_corroborated=len(media_rows),
                official_club_season_facts_corroborated=len(official_club_facts),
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
