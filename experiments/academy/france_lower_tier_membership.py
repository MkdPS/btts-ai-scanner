"""Positive French lower-tier membership solely for documentary coverage.

National and National 2 are third and fourth tiers, respectively.
No market value, cross-tier rank equivalence, or admission is inferred.
"""
from datetime import date

REVIEWED = "2026-12-31"
# Season start, tier, competition, group (if applicable), source type, URL, exact observed names.
GROUPS = (
    (2021, 3, "National", None, "secondary_final_table", "https://www.rsssf.org/tablesf/fran2022.html",
     ("Annecy FC", "Laval", "Red Star", "Boulogne")),
    (2022, 3, "National", None, "secondary_final_table", "https://www.rsssf.org/tablesf/fran2023.html",
     ("Dunkerque", "Red Star", "Nancy")),
    (2022, 4, "National 2", "B", "official_final_table", "https://media.fff.fr/uploads/document/cfbdfe2ac6c75057ab7698072f1031d8.pdf#page=17",
     ("Boulogne",)),
    (2023, 3, "National", None, "secondary_final_table", "https://rsssf.org/tablesf/fran2024.html",
     ("Red Star", "Dijon", "Nancy", "Sochaux")),
    (2023, 4, "National 2", "C", "official_final_table", "https://media.fff.fr/uploads/documents/pv-cfps-13062024.pdf#page=25",
     ("Boulogne",)),
    (2024, 3, "National", None, "secondary_final_table", "https://www.rsssf.org/tablesf/fran2025.html",
     ("Nancy", "Boulogne", "Dijon", "Sochaux")),
    (2025, 3, "National", None, "secondary_final_table", "https://rsssf.org/tablesf/fran2026.html",
     ("Dijon", "Sochaux")),
)


def evidence(country, division, name, years, cutoff, existing_path):
    if (country, division) != ("FR", 2):
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier, league=league, group=group,
              source_type=source_type, source_url=url, reviewed_date=REVIEWED,
              admission_use=False)
         for year, tier, league, group, source_type, url, clubs in GROUPS
         if year in years and year not in known and name in clubs),
        key=lambda row: row["season_start"])
