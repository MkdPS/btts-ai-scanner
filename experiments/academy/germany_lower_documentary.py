"""Supplemental lower-tier sporting history, not an eligibility input."""
from collections import Counter
from datetime import date
import json
from pathlib import Path

from experiments.academy.germany_documentary import (
    REGISTRY as BASE_REGISTRY, require, source_ok, summarize as summarize_base,
)

REGISTRY = Path(__file__).with_name("germany_lower_tier_history.json")
TABLE_HOSTS = {3: {"datencenter.dfb.de"}, 4: {"www.sbfv.de"}}
RANK_HOSTS = {"www.fussball.de"}
STATS = {"played", "wins", "draws", "losses", "goals_for", "goals_against", "points"}


def summarize(registry, base):
    base_summary = summarize_base(base)
    require(registry["schema"] == "academy-germany-lower-tier-history-v1"
            and registry["mode"] == "documentary_only"
            and registry["strict_classifications"] == 0
            and registry["production_selections"] == 0,
            "documentary only")
    require(registry["base_registry"] == BASE_REGISTRY.name, "wrong base register")
    day = date.fromisoformat(registry["review_date"])
    require(day >= date.fromisoformat(base["review_date"]), "supplement predates base")
    years = set(range(day.year - 5, day.year))
    known = {(t["season_start"], r["club"]) for t in base["seasons"] for r in t["rows"]}
    clubs = {club for _, club in known}
    missing = {(year, club) for year in years for club in clubs} - known
    recorded = set()
    counts = Counter()
    keys = set()
    rank_only = 0
    for table in registry["seasons"]:
        year, tier, competition = (table[k] for k in ("season_start", "division", "competition"))
        key = (year, tier, competition)
        require(year in years and key not in keys and tier in (3, 4), "invalid or repeated lower-tier table")
        keys.add(key)
        require((tier == 3 and competition == "3. Liga") or
                (tier == 4 and competition in {"Regionalliga Südwest", "Regionalliga West"}),
                "wrong competition tier")
        kind = table["source_type"]
        require((kind == "official_final_table" and source_ok(table["source_url"], TABLE_HOSTS[tier])) or
                (tier == 4 and kind == "official_club_season_rank"
                 and source_ok(table["source_url"], RANK_HOSTS)), "wrong source type or host")
        ranks = set()
        for row in table["rows"]:
            rank, club = row["rank"], row["club"]
            membership = (year, club)
            require(membership in missing and membership not in recorded,
                    "unwanted club-season or duplicate; cannot replace D1/D2")
            recorded.add(membership)
            require(type(rank) is int and 1 <= rank <= 20 and rank not in ranks, "invalid rank")
            ranks.add(rank)
            require(set(row) == ({"rank", "club"} | (STATS if kind == "official_final_table" else set())),
                    "unexpected fields or incomplete official stats")
            if kind == "official_final_table":
                require(all(type(row[k]) is int and row[k] >= 0 for k in STATS), "invalid counts")
                expected = 36 if (tier, year) in {(3, 2021), (4, 2021)} else 38 if tier == 3 else 34
                require(row["played"] == expected == row["wins"] + row["draws"] + row["losses"]
                        and row["points"] == 3 * row["wins"] + row["draws"], "invalid points or match count")
            else:
                rank_only += 1
            counts[tier] += 1
        require(ranks, "empty table")
    require(recorded == missing, "missing club-seasons not completed")
    exceptions = set()
    for entry in registry["exceptions"]:
        key = (entry["season_start"], entry["division"])
        published = date.fromisoformat(entry["published_date"])
        require(key in {(2021, 3), (2022, 3)} and key not in exceptions
                and published.year in {key[0], key[0]+1} and published <= day
                and source_ok(entry["source_url"], {"www.dfb.de"}) and entry["note"],
                "invalid competition exception")
        exceptions.add(key)
    require(exceptions == {(2021, 3), (2022, 3)}, "missing documented exceptions")
    return dict(clubs=len(clubs), club_seasons=len(known | recorded),
                complete_rank_histories=len(clubs), d3_rows=counts[3], d4_rows=counts[4],
                rank_only_rows=rank_only, full_stat_rows=len(known | recorded) - rank_only,
                complete_top_two_histories=base_summary["complete_top_two_histories"],
                strict_classifications=0, production_selections=0)


def load_registry():
    return summarize(json.loads(REGISTRY.read_text(encoding="utf-8")),
                     json.loads(BASE_REGISTRY.read_text(encoding="utf-8")))
