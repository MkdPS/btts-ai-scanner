"""Positive historical English lower-tier memberships, not admission evidence.

RSSSF final league tables (their Division 1/2 mean EFL League One/Two).
Only missing path years for exact, identity-resolved observed Championship
clubs may be documented. No rank equivalence or market values are inferred.
"""
from datetime import date

REVIEWED = "2026-12-31"
# Season start, actual tier, league, exact observed club names.
GROUPS = (
    (2021, 3, "League One", ("Bolton Wanderers", "Portsmouth", "Charlton Athletic", "Lincoln City")),
    (2021, 5, "National League", ("Wrexham",)),
    (2022, 3, "League One", ("Bolton Wanderers", "Derby County", "Portsmouth", "Charlton Athletic", "Lincoln City")),
    (2022, 5, "National League", ("Wrexham",)),
    (2023, 3, "League One", ("Portsmouth", "Derby County", "Bolton Wanderers", "Lincoln City", "Charlton Athletic")),
    (2023, 4, "League Two", ("Wrexham",)),
    (2024, 3, "League One", ("Birmingham City", "Wrexham", "Charlton Athletic", "Bolton Wanderers", "Lincoln City")),
    (2025, 3, "League One", ("Lincoln City", "Cardiff City", "Bolton Wanderers")),
)
SOURCES = {
    2021: "https://www.rsssf.org/tablese/eng2022.html",
    2022: "https://www.rsssf.org/tablese/eng2023.html",
    2023: "https://www.rsssf.org/tablese/eng2024.html",
    2024: "https://www.rsssf.org/tablese/eng2025.html",
    2025: "https://rsssf.org/tablese/eng2026.html",
}


def evidence(country, division, name, years, cutoff, existing_path):
    if (country, division) != ("EN", 2):
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier, league=league,
              source_type="secondary_final_table", source_url=SOURCES[year],
              reviewed_date=REVIEWED, admission_use=False)
         for year, tier, league, clubs in GROUPS
         if year in years and year not in known and name in clubs),
        key=lambda row: row["season_start"])
