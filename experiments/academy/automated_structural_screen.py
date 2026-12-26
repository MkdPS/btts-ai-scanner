"""Automated documentary screening; never grants production eligibility."""
import json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]

def screen(root=ROOT):
    scope = json.loads((root / "docs/league-acceleration-scope-approved-2026-12-22.json").read_text())
    histories = defaultdict(list)
    for path in sorted((root / "experiments/academy").glob("*sporting_history.json")):
        data = json.loads(path.read_text())
        country = data.get("country")
        if path.name == "germany_sporting_history.json" and data.get("schema") == "academy-germany-sporting-history-v1" and country is None:
            country = "DE"
        for season in data.get("seasons", []):
            histories[(country, season.get("division"))].append((path.name, season))
    result = []
    for entry in scope["rows"]:
        if entry["status"] == "excluded_by_user":
            continue
        key = entry["country"], entry["division"]
        tables = histories[key]
        ranks = defaultdict(dict)
        issues = []
        seen = set()
        for source, table in tables:
            year = table.get("season_start")
            stage = table.get("stage", "unknown")
            if type(year) is not int:
                issues.append("unknown_season")
                continue
            if (year, stage) in seen:
                issues.append("duplicate_season_stage")
                continue
            seen.add((year, stage))
            rows = table.get("rows", [])
            names = [r.get("club") for r in rows]
            positions = [r.get("rank") for r in rows]
            if not rows or any(not isinstance(n, str) or not n for n in names) or len(set(names)) != len(names) or any(type(p) is not int or p < 1 for p in positions) or len(set(positions)) != len(positions):
                issues.append("invalid_or_grouped_table")
                continue
            for row in rows:
                ranks[row["club"]][(year, stage)] = row["rank"]
        clubs = []
        for club, history in sorted(ranks.items()):
            clubs.append({"club": club, "observations": [{"season": y, "stage": s, "rank": r} for (y,s),r in sorted(history.items())], "certified": False, "activation": False})
        result.append({"country": key[0], "division": key[1], "provider_status": entry["status"], "tables": len(tables), "sources": sorted({p for p,t in tables}), "issues": sorted(set(issues)), "clubs": clubs, "pending": ["stable_identity", "final_stage_and_source_verification", "dated_relative_transfermarkt", "sporting_qualifications", "match_statistics_and_method_tests"], "certified": False, "activation": False})
    return {"schema": "automated-structural-screen-v1", "production_activation": False, "leagues": result}

if __name__ == "__main__":
    print(json.dumps(screen(), ensure_ascii=False, indent=2))
