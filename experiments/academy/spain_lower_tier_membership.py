"""Positive Spanish lower-tier historical membership, documentary only.

Primera Federación (Primera RFEF) is tier 3; Segunda Federación tier 4.
RSSSF records the explicit Celta B to Celta Fortuna rename in March 2023.
No rank/market equivalence, reserve-team eligibility or admission is inferred.
"""
from datetime import date

REVIEWED = "2026-12-31"
SOURCES = {
    2021: "https://www.rsssf.org/tabless/span2022.html",
    2022: "https://rsssf.org/tabless/span2023.html",
    2023: "https://rsssf.org/tabless/span2024.html",
    2024: "https://rsssf.org/tabless/span2025.html",
    2025: "https://www.rsssf.org/tabless/span2026.html",
}
RFEF22 = "https://rfef.es/sites/default/files/2023-07/MEMORIA%202022.pdf"
RFEF25 = "https://rfef.es/sites/default/files/2026-06/MEMORIA_RFEF_2024-2025_AAFF_interactivo_web.pdf#page=121"
# Season start, tier, group, official source override, exact observed names.
GROUPS = (
    (2021, 3, "1", None, ("Celta Fortuna",)),
    (2021, 3, "2", None, ("FC Andorra", "Albacete", "Sabadell", "Castellón")),
    (2021, 4, "4", RFEF22, ("Córdoba", "AD Ceuta FC")),
    (2021, 4, "5", RFEF22 + "#page=121", ("Eldense",)),
    (2022, 3, "1", None, ("Celta Fortuna", "Córdoba", "AD Ceuta FC")),
    (2022, 3, "2", None, ("Eldense", "Castellón", "Real Sociedad B", "Sabadell")),
    (2023, 3, "1", None, ("Celta Fortuna", "Real Sociedad B", "Sabadell")),
    (2023, 3, "2", None, ("Castellón", "Córdoba", "AD Ceuta FC")),
    (2024, 3, "1", None, ("Real Sociedad B", "FC Andorra", "Celta Fortuna")),
    (2024, 3, "2", None, ("AD Ceuta FC",)),
    (2024, 4, "3", RFEF25, ("Sabadell",)),
    (2025, 3, "1", None, ("Tenerife", "Celta Fortuna")),
    (2025, 3, "2", None, ("Eldense", "Sabadell")),
)


# Current D1 clubs with positive historical third-tier records.
D1_GROUPS = (
    (2021, 3, "1", None, ("Deportivo A Coruña", "Racing Santander")),
    (2022, 3, "1", None, ("Deportivo A Coruña",)),
    (2023, 3, "1", None, ("Deportivo A Coruña",)),
    (2023, 3, "2", None, ("Málaga",)),
)


def evidence(country, division, name, years, cutoff, existing_path):
    if country != "ES" or division not in (1, 2):
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier,
              league="Primera Federación" if tier == 3 else "Segunda Federación",
              group=group, source_type="official_final_table" if official else "secondary_final_table",
              source_url=official or SOURCES[year], reviewed_date=REVIEWED, admission_use=False)
         for year, tier, group, official, clubs in (GROUPS if division == 2 else D1_GROUPS)
         if year in years and year not in known and name in clubs),
        key=lambda row: row["season_start"])
