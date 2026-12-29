"""Five completed D1 tables per country; documentary only, never eligibility."""
from collections import Counter
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
FILES = {"CY": "cyprus", "NO": "norway", "SA": "saudi_arabia", "RO": "romania",
         "IL": "israel", "WA": "wales", "ZA": "south_africa", "MA": "morocco",
         "AE": "uae", "DZ": "algeria"}
COUNTS = {"CY": (12, 14, 14, 14, 14), "NO": (16,) * 5, "SA": (16, 16, 18, 18, 18),
          "RO": (16,) * 5, "IL": (14,) * 5, "WA": (12,) * 5,
          "ZA": (16, 16, 16, 15, 16), "MA": (16,) * 5, "AE": (14,) * 5,
          "DZ": (18, 16, 16, 16, 16)}
RSSSF = {"CY": "c/cyp", "SA": "s/sau", "RO": "r/roem", "IL": "i/isra",
         "WA": "w/wal", "ZA": "z/zaf", "MA": "m/maro", "AE": "u/uae", "DZ": "a/alg"}
NFF_IDS = {2022: 181484, 2023: 186850, 2024: 192924, 2025: 199603, 2026: 206092}
NFF_SUFFIX = {2022: "&underside=kamper", 2023: "&underside=kamper",
              2024: "", 2025: "&underside=statistikk", 2026: "&underside=tabellen"}
DEDUCTIONS = {
    ("RO", 2021): {"CS Gaz Metan Mediaș": -22},
    ("RO", 2022): {"AFC Hermannstadt (Sibiu)": -9},
    ("WA", 2021): {"Connah's Quay Nomads": -18},
    ("WA", 2022): {"Airbus UK Broughton": -3},
    ("WA", 2023): {"Pontypridd United": -6},
    ("IL", 2023): {"Maccabi Haifa": -2, "Bnei-Sakhnin": -1,
                   "Hapoel Tel-Aviv": -1, "Beitar Jerusalem": -5},
    ("IL", 2024): {"Hapoel Be'er-Sheva": -1, "Maccabi Haifa": -1},
    ("IL", 2025): {"Hapoel Tel-Aviv": -2, "Ironi Tiberias": -8},
}
OFFICIAL_DECISIONS = {
    ("RO", 2022): "https://www.frf.ro/comunicari/comunicate-frf/tas-a-validat-decizia-sanctionarii-afc-hermannstadt/",
    ("WA", 2023): "https://faw.cymru/cymru-leagues/news/faw-statement-pontypridd-united/",
}
VOID = {("CY", 2022): {"Apollon Limassol", "AEL Limassol"},
        ("IL", 2024): {"Hapoel Be'er-Sheva", "Bnei-Sakhnin"}}
ROYAL_AM_SOURCE = "https://www.sabcnews.com/sabcnews/psl-terminates-royal-am-membership/"
NFF_AWARDED = "https://www.fotball.no/lov-og-reglement/beslutninger-fra-utvalg/2025/valerenga---kristiansund-settes-til-3-0/"
FIELDS = ("played", "wins", "draws", "losses", "goals_for", "goals_against", "points")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table_source(country, year):
    if country == "NO":
        return f"https://www.fotball.no/fotballdata/turnering/hjem/?fiksId={NFF_IDS[year]}{NFF_SUFFIX[year]}"
    folder, slug = RSSSF[country].split("/")
    return f"https://www.rsssf.org/tables{folder}/{slug}{year + 1}.html"


def summarize(registry):
    require(set(registry) == {"schema", "country", "review_date", "mode", "strict_classifications",
                              "production_selections", "source_notes", "seasons"}, "registry fields")
    require(registry["schema"] == "academy-regional-d1-sporting-history-v1"
            and registry["mode"] == "documentary_only"
            and registry["strict_classifications"] == registry["production_selections"] == 0,
            "documentary only")
    c = registry["country"]
    require(c in FILES and registry["review_date"] in (("2026-12-21","2026-12-29") if c=="SA" else ("2026-12-21",)), "registry scope")
    if c=="SA" and registry["review_date"]=="2026-12-29":
        source = "https://www.spl.com.sa/en/match/733e8af8982b4eeabffca6799d8f9051/%D9%86%D9%8A%D9%88%D9%85-vs-%D8%A7%D9%84%D8%A7%D8%AA%D9%81%D8%A7%D9%82"
        require(any(item.get("source_url")==source and "identity correction" in item.get("note","") for item in registry["source_notes"]), "Saudi identity corroboration")
        rows = [r for t in registry["seasons"] if t.get("season_start")==2025 for r in t["rows"] if r.get("rank")==8]
        require(len(rows)==1 and (rows[0].get("club"),rows[0].get("source_club"),rows[0].get("played"),rows[0].get("points"),rows[0].get("goals_for")-rows[0].get("goals_against"))==("NEOM SC","Al-Nojoom",34,45,-5), "Saudi corrected rank identity")
    for item in registry["source_notes"]:
        require(set(item) == {"note", "source_url"} and item["note"]
                and urlparse(item["source_url"]).scheme == "https", "source note")
    years = list(range(2022, 2027) if c == "NO" else range(2021, 2026))
    tables = registry["seasons"]
    require([t["season_start"] for t in tables] == years, "five complete seasons")
    clubs = Counter()
    official = adjustments = confirmed = voids = exclusions = 0
    for s, n in zip(tables, COUNTS[c]):
        y = s["season_start"]
        key = (c, y)
        require(set(s) <= {"season_start", "division", "stage", "source_type", "source_url",
                           "rows", "void_match", "excluded_club", "awarded_match_note"},
                "unexpected table field")
        require(type(s["division"]) is int and s["division"] == 1, "D1 only")
        require(s["stage"] == ("regular_stage" if c in ("CY", "RO", "IL", "WA")
                               else "regular_season"), "wrong competition stage")
        kind = "official_final_table" if c == "NO" else "secondary_final_table"
        require(s["source_url"] == table_source(c, y) and s["source_type"] == kind,
                "wrong source/season/type")
        official += kind == "official_final_table"
        rows = s["rows"]
        require(len(rows) == n and [r["rank"] for r in rows] == list(range(1, n + 1)),
                "incomplete table")
        require(len({r["club"] for r in rows}) == n, "duplicate club")
        require([r["points"] for r in rows] == sorted((r["points"] for r in rows), reverse=True),
                "points order")
        void = VOID.get(key, set())
        if void:
            meta = s.get("void_match", {})
            require(set(meta.get("clubs", [])) == void and meta.get("source_url") == s["source_url"]
                    and meta.get("note"), "documented void required")
            voids += 1
        else:
            require("void_match" not in s, "unexpected void")
        if key == ("ZA", 2024):
            meta = s.get("excluded_club", {})
            require(meta.get("club") == "Royal AM" and meta.get("source_url") == ROYAL_AM_SOURCE
                    and meta.get("note") and "Royal AM" not in {r["club"] for r in rows},
                    "Royal AM exclusion")
            exclusions += 1
        else:
            require("excluded_club" not in s, "unexpected exclusion")
        if key == ("NO", 2025):
            meta = s.get("awarded_match_note", {})
            require(meta.get("source_url") == NFF_AWARDED and meta.get("note"), "awarded match note")
        else:
            require("awarded_match_note" not in s, "unexpected awarded match note")
        deductions = DEDUCTIONS.get(key, {})
        observed = {}
        for r in rows:
            require(set(r) <= {"rank", "club", "source_club", *FIELDS, "points_adjustment"},
                    "unexpected row field; no qualitative labels")
            require(type(r["rank"]) is int and isinstance(r["club"], str) and r["club"].strip()
                    and "�" not in r["club"], "identity/rank")
            if "source_club" in r:
                require(isinstance(r["source_club"], str) and r["source_club"].strip()
                        and r["source_club"] != r["club"], "invalid source identity")
            require(all(type(r[k]) is int and (r[k] >= 0 or k == "points") for k in FIELDS),
                    "invalid integer")
            expected = 2 * (n - 1) - (r["club"] in void)
            require(r["played"] == expected == r["wins"] + r["draws"] + r["losses"],
                    "invalid match count")
            delta = r["points"] - 3 * r["wins"] - r["draws"]
            adj = r.get("points_adjustment")
            if delta:
                require(delta == deductions.get(r["club"]) and adj and adj["value"] == delta
                        and adj["note"], "undocumented deduction")
                decision = OFFICIAL_DECISIONS.get(key)
                require((adj["source_type"], adj["source_url"]) ==
                        (("official", decision) if decision else ("secondary", s["source_url"])),
                        "deduction provenance")
                observed[r["club"]] = delta
                adjustments += 1
                confirmed += decision is not None
            else:
                require(adj is None, "spurious adjustment")
            clubs[r["club"]] += 1
        require(observed == deductions, "missing known deduction")
        require(sum(r["wins"] for r in rows) == sum(r["losses"] for r in rows)
                and sum(r["goals_for"] for r in rows) == sum(r["goals_against"] for r in rows)
                and sum(r["draws"] for r in rows) % 2 == 0, "table imbalance")
    return {"country": c, "tables": len(tables), "club_seasons": sum(clubs.values()),
            "club_identities": len(clubs), "five_season_d1_histories": sum(v == 5 for v in clubs.values()),
            "official_tables": official, "secondary_tables": len(tables) - official,
            "deductions": adjustments, "official_deductions": confirmed,
            "void_matches": voids, "excluded_clubs": exclusions,
            "strict_classifications": 0, "production_selections": 0}


def load_registry(country):
    return json.loads((ROOT / f"{FILES[country]}_d1_sporting_history.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    print(json.dumps([summarize(load_registry(c)) for c in FILES], indent=2))
