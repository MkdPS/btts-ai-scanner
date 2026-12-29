"""Positive division membership changes, never administrative promotion proof.

Only compare exact archived club names across consecutive, complete ranked
tables in both divisions. The Belgian 2024/25 D2 table has 15 ranked clubs
after Deinze's results were annulled; absence is never evidence.
"""
from datetime import date
from urllib.parse import urlparse

EXPECTED = {
    "AT": {2021:(12,16),2022:(12,16),2023:(12,16),2024:(12,16),2025:(12,15)},
    "FR": {2021:(20,20),2022:(20,20),2023:(18,20),2024:(18,18),2025:(18,18)},
    "DE": {y:(18,18) for y in range(2021,2026)},
    "ES": {y:(20,22) for y in range(2021,2026)},
    "EN": {y: (20, 24) for y in range(2021, 2026)},
    "IT": {y: (20, 20) for y in range(2021, 2026)},
    "NL": {y: (18, 20) for y in range(2021, 2026)},
    "SC": {y: (12, 10) for y in range(2021, 2026)},
    "DK": {y: (12, 12) for y in range(2021, 2026)},
    "TR": {2021:(20,19),2022:(19,19),2023:(20,18),2024:(19,20),2025:(18,20)},
    "CH": {2021: (10, 10), 2022: (10, 10), 2023: (12, 10), 2024: (12, 10), 2025: (12, 10)},
    "PT": {y: (18, 18) for y in range(2021, 2026)},
    "GR": {2021:(14,34),2022:(14,30),2023:(14,24),2024:(14,20),2025:(14,20)},
    "IL": {y:(14,16) for y in range(2021,2026)},
    "RO": {2021:(16,20),2022:(16,20),2023:(16,20),2024:(16,20),2025:(16,22)},
    "SA": {2021:(16,20),2022:(16,18),2023:(18,18),2024:(18,18),2025:(18,18)},
    "AE": {2021:(14,15),2022:(14,17),2023:(14,16),2024:(14,14),2025:(14,15)},
    "ZA": {2021:(16,16),2022:(16,16),2023:(16,16),2024:(15,16),2025:(16,16)},
    "BE": {2021: (18, 8), 2022: (18, 12), 2023: (16, 16), 2024: (16, 15), 2025: (16, 17)},
}
BELGIUM_EXCEPTION_SOURCE = "https://rsssf.org/tablesb/belg2025.html"


def _valid_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _source_ok(value):
    try:
        u = urlparse(value)
        return u.scheme == "https" and bool(u.hostname) and not u.username and not u.password
    except (ValueError, TypeError, AttributeError):
        return False


def _reviewed_round_robin(archive, table, country, division, expected):
    """Recognize only these archived, fully played single-stage tables."""
    known = {"DE":"germany_sporting_history.json",
             "ES":"spain_sporting_history.json",
             "FR":"france_sporting_history.json"}
    return (known.get(country) == archive and table.get("stage") in (None, "regular_season")
            and (country != "FR" or division in (1, 2))
            and len(table.get("rows", [])) == expected
            and all(isinstance(row, dict) and row.get("played") == 2*(expected-1)
                    for row in table["rows"]))


def _table(history, country, division, year, cutoff):
    expected = EXPECTED[country][year][division - 1]
    matches = [(archive, reviewed, t) for archive, reviewed, t in history.get((country, division), [])
               if t.get("season_start") == year and t.get("division") == division
               and _valid_date(reviewed) and reviewed <= cutoff
               and ((_reviewed_round_robin(archive,t,country,division,expected) if country in ("FR","DE","ES")
                      else t.get("stage") in ("regular_stage", "regular_season", "final")) or
                    (country=="IT" and archive=="italy_sporting_history.json" and t.get("stage") is None
                     and all(r.get("played")==38 for r in t.get("rows",[]))))]
    # Greece D2 has two separate ranked groups; never fabricate a combined rank.
    if country == "GR" and division == 2:
        if cutoff < "2026-12-27" or len(matches) != 2 or {t.get("group") for _,_,t in matches} != {"North","South"}:
            return None
        clubs = set()
        groups = []
        for archive, reviewed, t in matches:
            rows = t.get("rows", [])
            if (t.get("source_type") != "secondary_final_table" or not _source_ok(t.get("source_url"))
                    or len(rows) != expected//2 or any(not isinstance(r,dict) or type(r.get("rank")) is not int
                        or not isinstance(r.get("club"),str) or not r["club"].strip() or r["club"] != r["club"].strip() for r in rows)
                    or {r["rank"] for r in rows} != set(range(1,expected//2+1))):
                return None
            names = {r["club"] for r in rows}
            if len(names) != expected//2 or names & clubs:
                return None
            clubs |= names
            groups.append(dict(group=t["group"],archive=archive,reviewed_date=reviewed,source_url=t["source_url"],ranked_clubs=len(names)))
        return clubs,dict(archive=matches[0][0], reviewed_date=max(r for _,r,_ in matches),source_url=matches[0][2]["source_url"],source_type="secondary_final_table",stage="separate_regular_groups",ranked_clubs=expected,groups=groups)
    if len(matches) != 1:
        return None
    archive, reviewed, t = matches[0]
    if (t.get("source_type") not in ("official_final_table", "secondary_final_table")
        or not _source_ok(t.get("source_url"))):
        return None
    rows = t.get("rows", [])
    if not isinstance(rows, list) or len(rows) != expected:
        return None
    if any(not isinstance(r, dict) or type(r.get("rank")) is not int
           or not isinstance(r.get("club"), str) or not r["club"].strip()
           or r["club"] != r["club"].strip() for r in rows):
        return None
    clubs = {r["club"] for r in rows}
    if len(clubs) != expected or {r["rank"] for r in rows} != set(range(1, expected+1)):
        return None
    evidence = dict(archive=archive, reviewed_date=reviewed, source_url=t["source_url"],
                    source_type=t["source_type"], stage=t.get("stage") or "archived_single_stage", ranked_clubs=expected)
    if (country, division, year) == ("BE", 2, 2024):
        if cutoff < "2026-12-26":
            return None
        evidence.update(roster_caveat="Deinze_results_annulled_not_in_ranked_table",
                        roster_caveat_source=BELGIUM_EXCEPTION_SOURCE,
                        roster_caveat_reviewed_date="2026-12-26")
    if (country, division, year) == ("AT", 2, 2025):
        if cutoff < "2026-12-29":
            return None
        evidence.update(roster_caveat="SV_Stripfing_results_annulled_not_in_ranked_table",
                        roster_caveat_source=t["source_url"],roster_caveat_reviewed_date="2026-12-29")
    for key, caveat in {("ZA",1,2024):"Royal_AM_results_annulled_not_in_ranked_table",("RO",2,2024):"Mioveni_and_Viitorul_Pandurii_unranked"}.items():
        if (country,division,year) == key:
            if cutoff < "2026-12-27":
                return None
            evidence.update(roster_caveat=caveat,roster_caveat_source=t["source_url"],roster_caveat_reviewed_date="2026-12-27")
    if country == "SA" and division == 2:
        if (archive != "saudi-d2-membership-2026-12-29.json" or reviewed != "2026-12-29"
                or t.get("source_url") != f"https://www.rsssf.org/tabless/sau{year+1}.html"):
            return None
        if year == 2024:
            correction = t.get("identity_correction")
            if (correction != {"printed_club":"Al-Nojoom","verified_club":"NEOM SC","rank":1,"played":34,"points":79,
                    "official_source_url":"https://www.saff.com.sa/en/championship.php?id=252",
                    "secondary_source_url":"https://www.transfermarkt.com/saudi-first-division-league/tabelle/wettbewerb/SA2L/saison_id/2024"}
                    or {"rank":1,"club":"NEOM SC"} not in rows or "Al-Nojoom" in clubs):
                return None
            evidence["identity_correction"] = correction
        if year in (2021,2025):
            source = ("https://www.national-football-teams.com/club/21375/2021_1/Al_Diriyah_Club.html" if year==2021
                      else "https://saff.com.sa/en/championship.php?id=334")
            if (t.get("diriyah_identity_source_url") != source
                    or {"rank":17 if year==2021 else 3,"club":"Al-Draih"} not in rows):
                return None
            evidence["diriyah_identity_source_url"] = source
    if country == "AE" and division == 2:
        if archive != "uae-d2-membership-2026-12-29.json" or reviewed != "2026-12-29":
            return None
        if year == 2021:
            correction = t.get("rank_correction")
            if correction != {"club":"Masfut", "printed_rank":9, "verified_rank":8,
                    "secondary_source_url":"https://tribuna.com/en/clubs/al-taawon-uae/table/2021-2022/division-1-uae/"} or not any(r == {"club":"Masfut","rank":8} for r in rows):
                return None
            evidence["rank_correction"] = correction
        if year in (2022,2023,2024):
            caveat = {2022:"remaining_match_possibly_cancelled",2023:"Ramms_withdrew_unranked",
                      2024:"three_non_entries_cause_unknown"}[year]
            evidence.update(roster_caveat=caveat, roster_caveat_source=t["source_url"],
                            roster_caveat_reviewed_date=reviewed)
    return clubs, evidence


def inventory(history, country, years, cutoff):
    """Return pairs with usable evidence and exact-name positive transitions."""
    if country not in EXPECTED or not _valid_date(cutoff):
        return [], []
    tables = {}
    for year in sorted(set(years) & EXPECTED[country].keys()):
        a, b = (_table(history, country, division, year, cutoff) for division in (1, 2))
        if a and b and not a[0] & b[0]:
            tables[year] = {1: a, 2: b}
    covered, observations = [], []
    for year in sorted(tables):
        if year-1 not in tables:
            continue
        covered.append(year)
        for old, new in ((2, 1), (1, 2)):
            previous, following = tables[year-1][old], tables[year][new]
            for club in sorted(previous[0] & following[0]):
                observations.append(dict(club=club, from_season_start=year-1, to_season_start=year,
                    from_division=old, to_division=new, observation="observed_division_change",
                    administrative_cause_verified=False, from_evidence=previous[1], to_evidence=following[1]))
    return covered, observations


def for_club(history, country, division, exact_names, years, cutoff):
    if division != 1:
        return [], []
    covered, observations = inventory(history, country, years, cutoff)
    # Multiple aliases occurring in the same ranked season may denote different
    # clubs, so do not join observations in that case.
    for year in set(covered) | {y-1 for y in covered}:
        tables = [_table(history, country, d, year, cutoff) for d in (1, 2)]
        if all(tables) and len((tables[0][0] | tables[1][0]) & exact_names) > 1:
            return covered, []
    matched = [r for r in observations if r["club"] in exact_names]
    if len({r["club"] for r in matched}) > 1:
        matched = []
    return covered, matched


def membership_path(history, country, exact_names, years, cutoff):
    """Document each season's actual division, never infer from absence.

    Both full ranked rosters must be validated and disjoint. A positive
    membership can explain a missing D1 rank without making the D2 rank
    comparable to a D1 rank or weakening a five-season certification.
    """
    if country not in EXPECTED or not _valid_date(cutoff):
        return []
    years = sorted(set(years) & EXPECTED[country].keys())
    result = []
    for year in years:
        a, b = (_table(history, country, d, year, cutoff) for d in (1, 2))
        if not a or not b or a[0] & b[0]:
            continue
        hits = [(division, name, table[1]) for division, table in ((1, a), (2, b))
                for name in sorted(table[0] & exact_names)]
        # Two simultaneous aliases are evidence of an identity collision,
        # not merely a missing season. Reject the entire ambiguous path.
        if len(hits) > 1:
            return []
        if not hits:
            continue
        division, name, evidence = hits[0]
        record = dict(season_start=year, division=division, club=name, evidence=evidence)
        # A regular-stage rank is not a final overall rank. In grouped
        # competitions preserve membership only; never synthesize a rank.
        if evidence["stage"] != "separate_regular_groups":
            matching = [r for archive, reviewed, table in history.get((country, division), [])
                        if archive == evidence["archive"] and reviewed == evidence["reviewed_date"]
                        and table.get("season_start") == year and table.get("source_url") == evidence["source_url"]
                        and (table.get("stage") or "archived_single_stage") == evidence["stage"]
                        for r in table.get("rows", []) if r.get("club") == name]
            if len(matching) == 1:
                record["rank_in_archived_stage"] = matching[0]["rank"]
        result.append(record)
    # A name collision across seasons is not a verified club history.
    if len({r["club"] for r in result}) > 1:
        return []
    return result
