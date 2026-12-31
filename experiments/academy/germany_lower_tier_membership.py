"""Positive German lower-tier memberships for documentary coverage only.

3. Liga is tier 3; Regionalliga Nordost is tier 4. DFB match records
verify membership without imputing rankings. No eligibility or market
equivalence follows from these records.
"""
from datetime import date

REVIEWED = "2026-12-31"
# Season start, tier, competition, source type, source URL, exact observed names.
GROUPS = (
    (2021, 3, "3. Liga", "official_final_table",
     "https://www.sbfv.de/fileadmin/user_upload/Nav_Service/Publikationen/Abschlusstabellen/AbschlusstabellenSBFV2021-2022.pdf#page=3",
     ("Magdeburg", "Eintracht Braunschweig", "Kaiserslautern", "VfL Osnabrück")),
    (2021, 4, "Regionalliga Nordost", "official_match_record",
     "https://datencenter.dfb.de/datencenter/regionalliga-nordost/2021-22/35-spieltag/sv-babelsberg-03-energie-cottbus-2328836",
     ("Energie Cottbus",)),
    (2022, 3, "3. Liga", "official_final_table",
     "https://datencenter.dfb.de/datencenter/3-liga/2022-23/-300",
     ("VfL Osnabrück", "Dynamo Dresden")),
    (2022, 4, "Regionalliga Nordost", "official_match_record",
     "https://datencenter.dfb.de/datencenter/regionalliga-nordost/2022-23/10-spieltag/energie-cottbus-fc-viktoria-1889-berlin-2344619",
     ("Energie Cottbus",)),
    (2023, 3, "3. Liga", "secondary_final_table",
     "https://www.sportschau.de/live-und-ergebnisse/fussball/deutschland-3-liga/se51886/2023-2024/tabelle",
     ("Dynamo Dresden", "Arminia Bielefeld")),
    (2023, 4, "Regionalliga Nordost", "official_match_record",
     "https://datencenter.dfb.de/datencenter/regionalliga-nordost/2023-24/2/energie-cottbus-fc-rot-weiss-erfurt-2356756",
     ("Energie Cottbus",)),
    (2024, 3, "3. Liga", "official_final_table",
     "https://datencenter.dfb.de/datencenter/3-liga/2024-2025/38-spieltag/",
     ("Arminia Bielefeld", "Dynamo Dresden", "VfL Osnabrück", "Energie Cottbus")),
    (2025, 3, "3. Liga", "official_final_table",
     "https://datencenter.dfb.de/datencenter/3-liga/2025-2026/38",
     ("VfL Osnabrück", "Energie Cottbus")),
)


def evidence(country, division, name, years, cutoff, existing_path):
    if (country, division) != ("DE", 2):
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier, league=league,
              source_type=source_type, source_url=url, reviewed_date=REVIEWED,
              admission_use=False)
         for year, tier, league, source_type, url, clubs in GROUPS
         if year in years and year not in known and name in clubs),
        key=lambda row: row["season_start"])
