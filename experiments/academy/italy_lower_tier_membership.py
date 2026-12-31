"""Reviewed Italian Serie C and Serie D membership, documentary only.

Positive membership evidence does not establish a final rank, market value,
promotion equivalence or eligibility. Exact observed D2 names only; known
provider identity collisions are excluded by the coverage caller.
"""
from datetime import date

REVIEWED = "2026-12-31"

# Season start, group, source type, source URL, exact observed club names.
GROUPS = (
    (2021, "A", "secondary_final_table", "https://www.transfermarkt.com/serie-c-girone-a/tabelle/wettbewerb/IT3A/saison_id/2021", ("Südtirol", "Padova", "Mantova")),
    (2021, "B", "secondary_final_table", "https://www.transfermarkt.com/serie-c-girone-b/tabelle/wettbewerb/IT3B/saison_id/2021", ("Modena", "Cesena", "Virtus Entella", "Carrarese")),
    (2021, "C", "secondary_final_table", "https://www.transfermarkt.com/serie-c-girone-c/tabelle/wettbewerb/IT3C/saison_id/2021", ("Catanzaro", "Palermo", "Avellino", "Juve Stabia")),
    (2022, "A", "official_league_schedule", "https://www.lega-pro.com/com/2223-20DIV.pdf#page=16", ("Mantova", "Padova")),
    (2022, "B", "official_league_schedule", "https://www.lega-pro.com/com/2223-20DIV.pdf#page=16", ("Cesena", "Carrarese", "Virtus Entella")),
    (2022, "C", "official_league_schedule", "https://www.lega-pro.com/com/2223-20DIV.pdf#page=16", ("Catanzaro", "Avellino", "Juve Stabia")),
    (2023, "A", "official_league_schedule", "https://www.lega-pro.com/com/2324-118DIV.pdf#page=3", ("Padova", "Mantova")),
    (2023, "B", "official_league_schedule", "https://www.lega-pro.com/com/2324-118DIV.pdf#page=3", ("Arezzo", "Cesena", "Virtus Entella", "Carrarese")),
    (2023, "C", "official_league_schedule", "https://www.lega-pro.com/com/2324-118DIV.pdf#page=3", ("Benevento", "Avellino", "Juve Stabia")),
    (2024, "A", "official_league_schedule", "https://www.lega-pro.com/com/2425-91DIV.pdf#page=3", ("Padova",)),
    (2024, "B", "official_league_schedule", "https://www.lega-pro.com/com/2425-91DIV.pdf#page=3", ("Ascoli", "Virtus Entella", "Arezzo")),
    (2024, "C", "official_league_schedule", "https://www.lega-pro.com/com/2425-91DIV.pdf#page=3", ("Avellino", "Benevento")),
    (2025, "B", "official_group_assignment", "https://www.lega-pro.com/com/2526-43L.pdf#page=1", ("Arezzo", "Ascoli")),
    (2025, "C", "official_group_assignment", "https://www.lega-pro.com/com/2526-43L.pdf#page=1", ("Benevento",)),
)


# Arezzo's two earlier seasons; source explicitly identifies tier and group.
SERIE_D = (
    (2021, "https://www.national-football-teams.com/club/22786/2022_1/Ss_Arezzo.html"),
    (2022, "https://www.national-football-teams.com/club/22786/2022_1/Ss_Arezzo.html"),
)


def evidence(country, division, name, years, cutoff, existing_path):
    """Only add a positive lower-tier membership to a missing path year."""
    if (country, division) != ("IT", 2):
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    result = []
    for year, group, source_type, url, clubs in GROUPS:
        if year not in years or year in known or name not in clubs:
            continue
        result.append(dict(season_start=year, division=3, league="Serie C",
                           group=group, source_type=source_type, source_url=url,
                           reviewed_date=REVIEWED, admission_use=False))
    if name == "Arezzo":
        for year, url in SERIE_D:
            if year in years and year not in known:
                result.append(dict(season_start=year, division=4, league="Serie D",
                                   group="E", source_type="secondary_documentary_table", source_url=url,
                                   reviewed_date=REVIEWED, admission_use=False))
    return sorted(result, key=lambda row: row["season_start"])
