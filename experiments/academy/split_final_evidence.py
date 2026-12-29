"""Full reviewed final tables after championship/relegation splits."""
import json

ARCHIVE = "docs/split-overall-finals-2026-12-28.json"
REVIEW = "2026-12-28"
SOURCES = {"DK": ("tablesd/den", 12), "GR": ("tablesg/grk", 14),
           "IL": ("tablesi/isra", 14), "RO": ("tablesr/roem", 16), "AT": ("tableso/oost", 12)}

def load(root):
    path = root / ARCHIVE
    return json.loads(path.read_text()) if path.exists() else {}

def complete(rows, n):
    return (isinstance(rows, list) and len(rows) == n
            and all(isinstance(r, dict) and type(r.get("rank")) is int
                    and isinstance(r.get("club"), str) and bool(r["club"].strip())
                    for r in rows)
            and len({r["club"] for r in rows}) == n
            and {r["rank"] for r in rows} == set(range(1, n+1)))

def for_club(archive, country, division, exact_names, first_year, cutoff, historical_tables):
    if (division != 1 or country not in SOURCES or first_year != 2026 or cutoff < REVIEW
            or archive.get("schema") != "academy-split-overall-finals-v1"
            or archive.get("review_date") != REVIEW):
        return []
    group = [a for a in archive.get("countries", []) if a.get("country") == country and a.get("division") == 1]
    if len(group) != 1:
        return []
    reviewed = group[0].get("review_date", REVIEW)
    if reviewed != ("2026-12-29" if country == "AT" else REVIEW) or cutoff < reviewed:
        return []
    path, n = SOURCES[country]
    output = []
    for y in range(2021, 2026):
        final = [t for t in group[0].get("seasons", []) if t.get("season_start") == y]
        base = [t for _, stamp, t in historical_tables if t.get("season_start") == y
                and t.get("division") == 1 and t.get("stage") == "regular_stage"
                and isinstance(stamp, str) and stamp <= cutoff]
        if len(final) != 1 or len(base) != 1:
            continue
        t = final[0]
        rows, regular = t.get("rows", []), base[0].get("rows", [])
        url = f"https://www.rsssf.org/{path}{y+1}.html"
        if t.get("stage") != "overall_final" or t.get("source_url") != url or not complete(rows,n) or not complete(regular,n):
            continue
        cuts = (4,8,n) if country == "GR" and y >= 2024 else (6,n)
        start = 1
        valid = True
        for end in cuts:
            if {r["club"] for r in rows if start <= r["rank"] <= end} != {r["club"] for r in regular if start <= r["rank"] <= end}:
                valid = False
            start = end+1
        def played(r):
            rank, club = r["rank"], r["club"]
            if country in ("DK", "AT"): return 32
            if country == "RO": return 40 if rank <= 6 else 39
            if country == "GR" and y >= 2024: return 32 if rank <= 8 else 36
            if country == "IL" and y == 2024:
                # The abandoned Hapoel Be'er-Sheva/Bnei-Sakhnin game was not
                # counted as played by RSSSF. Do not invent a played match.
                if club == "Hapoel Be'er-Sheva": return 35
                if club == "Bnei-Sakhnin": return 32
            return 36 if rank <= 6 else 33
        if not valid or any(type(r.get("played")) is not int or r["played"] != played(r) for r in rows):
            continue
        found = [r for r in rows if r["club"] in exact_names]
        if len(found) == 1:
            r = found[0]
            output.append(dict(season=y,stage="overall_final",club=r["club"],rank=r["rank"],
                source_url=url,reviewed_date=reviewed,archive=ARCHIVE,source_access="secondary_full_post_split"))
    return output
