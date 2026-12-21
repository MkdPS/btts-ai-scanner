"""Calendar-year D1 documentary registers; deliberately not an eligibility engine."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
FILES = {"CN": "china", "JP": "japan", "BR": "brazil", "AR": "argentina"}
YEARS = {c: tuple(range(2021, 2026) if c == "JP" else range(2022, 2027)) for c in FILES}
COUNTS = {"CN": (18, 16, 16, 16, 16), "JP": (20, 18, 18, 20, 20),
          "BR": (20,) * 5, "AR": (28, 28, 28, 30, 30)}
FIELDS = ("played", "wins", "draws", "losses", "goals_for", "goals_against", "points")
CN_DEDUCTIONS = {
    2022: {"Shanghai Shenhua": -6, "Wuhan Yangtze River": -9, "Hebei FC": -9},
    2026: {"Beijing Guoan": -5, "Shandong Taishan": -6, "Shanghai Port": -5,
           "Shanghai Shenhua": -10, "Zhejiang FC": -5, "Tianjin Jinmen Tiger": -10,
           "Henan FC": -6, "Wuhan Three Towns": -5, "Qingdao Hainiu": -7},
}
CFA_DECISION = "https://www.thecfa.cn/cftz/20260129/37309.html"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table_source(country, year):
    return {
        "JP": f"https://www.jleague.jp/en/j1/standings/{year}/",
        "BR": f"https://www.cbf.com.br/futebol-brasileiro/tabelas/campeonato-brasileiro/serie-a/{year}",
        "CN": ("https://m.dongqiudi.com/en/standings/43" if year == 2026
               else f"https://www.rsssf.org/tablesc/china{year}.html"),
        "AR": f"https://www.rsssf.org/tablesa/arg{year}.html",
    }[country]


def summarize(registry):
    require(registry["schema"] == "academy-calendar-d1-sporting-history-v1"
            and registry["mode"] == "documentary_only"
            and registry["strict_classifications"] == registry["production_selections"] == 0,
            "documentary only")
    c = registry["country"]
    require(c in FILES and registry["review_date"] == "2026-12-21", "registry scope")
    tables = registry["seasons"]
    require([s["season_start"] for s in tables] == list(YEARS[c]), "five complete seasons")
    clubs = Counter()
    adjustments = official = 0
    for s, n in zip(tables, COUNTS[c]):
        y = s["season_start"]
        require(type(s["division"]) is int and s["division"] == 1, "D1 only")
        stage = "annual_regular_group_stages" if c == "AR" and y >= 2025 else "regular_season"
        require(s["stage"] == stage, "wrong competition stage")
        require(s["source_url"] == table_source(c, y), "wrong source/season")
        kind = "official_final_table" if c in ("JP", "BR") else "secondary_final_table"
        require(s["source_type"] == kind, "wrong source type")
        official += kind == "official_final_table"
        rows = s["rows"]
        require(len(rows) == n and [r["rank"] for r in rows] == list(range(1, n + 1)),
                "incomplete table")
        require(len({r["club"] for r in rows}) == n, "duplicate club")
        require([r["points"] for r in rows] == sorted((r["points"] for r in rows), reverse=True),
                "points order")
        expected_games = (27 if y <= 2024 else 32) if c == "AR" else 2 * (n - 1)
        deductions = CN_DEDUCTIONS.get(y, {}) if c == "CN" else {}
        observed = {}
        for r in rows:
            require(set(r) <= {"rank", "club", "source_club", *FIELDS, "points_adjustment"},
                    "unexpected field; no qualitative labels")
            require(type(r["rank"]) is int and isinstance(r["club"], str) and r["club"].strip(),
                    "identity/rank")
            require(all(type(r[k]) is int and (r[k] >= 0 or k == "points") for k in FIELDS),
                    "invalid integer")
            require(r["played"] == expected_games == r["wins"] + r["draws"] + r["losses"],
                    "invalid match count")
            if "source_club" in r:
                require(isinstance(r["source_club"], str) and r["source_club"].strip()
                        and r["source_club"] != r["club"], "invalid source identity")
            delta = r["points"] - 3 * r["wins"] - r["draws"]
            adj = r.get("points_adjustment")
            if delta:
                require(delta == deductions.get(r["club"]) and adj and adj["value"] == delta
                        and adj["note"], "undocumented deduction")
                require((adj["source_type"], adj["source_url"]) ==
                        (("official", CFA_DECISION) if y == 2026 else ("secondary", s["source_url"])),
                        "deduction provenance")
                observed[r["club"]] = delta
                adjustments += 1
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
            "deductions": adjustments, "strict_classifications": 0, "production_selections": 0}


def load_registry(country):
    return json.loads((ROOT / f"{FILES[country]}_d1_sporting_history.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    print(json.dumps([summarize(load_registry(c)) for c in FILES], indent=2))
