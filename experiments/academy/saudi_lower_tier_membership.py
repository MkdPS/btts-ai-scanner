"""Saudi D1 current clubs' historical lower-tier membership, documentary only.

Saudi Second Division is tier 3; Third Division is tier 4.
Al-Suqor/Al-Suqour of Tabuk is NEOM's former name, not Al-Saqr.
"""
from datetime import date

REVIEWED = "2026-12-31"
RENAME = "https://www.neom.com/en-us/newsroom/neom-introduces-neom-sports-club"
# Observed club, season start, tier, historical name, source type, source URL.
RECORDS = (
    ("Al Riyadh", 2021, 3, "Al-Riyadh", "official_federation_season_report", "https://www.saff.com.sa/en/news.php?id=1490"),
    ("Neom SC", 2021, 4, "Al-Suqor", "official_federation_season_report", "https://www.saff.com.sa/en/news.php?id=1385"),
    ("Neom SC", 2022, 3, "Al-Suqour", "official_league_schedule", "https://www.saff.com.sa/en/news.php?id=1815"),
    ("Neom SC", 2023, 3, "NEOM", "official_federation_season_report", "https://www.saff.com.sa/en/news.php?id=2971"),
    ("Al Diriyah", 2022, 3, "Al-Diriyah", "official_league_schedule", "https://www.saff.com.sa/en/news.php?id=1724"),
    ("Al Diriyah", 2023, 3, "Al-Diriyah", "official_federation_season_report", "https://www.saff.com.sa/en/news.php?id=2971"),
    ("Al Diriyah", 2024, 3, "Al Diraiyah", "official_group_assignment", "https://www.saff.com.sa/en/teams.php?id=3&season=23"),
)


def evidence(country, division, name, years, cutoff, existing_path):
    if (country, division) != ("SA", 1):
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier,
              league="Saudi Second Division" if tier == 3 else "Saudi Third Division",
              historical_name=historical, source_type=kind, source_url=url,
              identity_source_urls=[RENAME] if club == "Neom SC" else [],
              reviewed_date=REVIEWED, admission_use=False)
         for club, year, tier, historical, kind, url in RECORDS
         if name == club and year in years and year not in known),
        key=lambda row: row["season_start"])
