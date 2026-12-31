"""Positive lower-tier memberships of seven observed D1 clubs.

This supplemental D1-only registry does not overlap the D2 registries.
Scottish League One and Israeli Liga Alef are tier three; Belgian
Division 2 ACFF and German Regionalliga are tier four.
Membership is documentary only, never rank or market equivalence.
"""
from datetime import date

REVIEWED = "2026-12-31"
# Country, exact observed club, season start, tier, league, source type, URL.
RECORDS = (
    ("EN", "Ipswich Town", 2021, 3, "League One", "secondary_final_table", "https://rsssf.org/tablese/eng2022.html"),
    ("EN", "Ipswich Town", 2022, 3, "League One", "secondary_documentary_table", "https://fbref.com/en/squads/b74092de/2022-2023/s11568/Ipswich-Town-Stats"),
    ("EN", "Sunderland", 2021, 3, "League One", "secondary_final_table", "https://rsssf.org/tablese/eng2022.html"),
    ("FR", "Le Mans", 2021, 3, "National", "secondary_final_table", "https://www.lequipe.fr/Football/national/saison-2021-2022/page-classement-equipes/general"),
    ("FR", "Le Mans", 2022, 3, "National", "secondary_final_table", "https://www.lequipe.fr/Football/national/saison-2022-2023/page-classement-equipes/general"),
    ("FR", "Le Mans", 2023, 3, "National", "secondary_final_table", "https://www.lequipe.fr/Football/national/saison-2023-2024/page-classement-equipes/general"),
    ("FR", "Le Mans", 2024, 3, "National", "secondary_final_table", "https://www.lequipe.fr/Football/national/saison-2024-2025/page-classement-equipes/general"),
    ("DE", "Elversberg", 2021, 4, "Regionalliga Südwest", "official_match_record", "https://datencenter.dfb.de/datencenter/regionalliga-suedwest/2021-22/38/sv-elversberg-fc-08-homburg-2330451"),
    ("DE", "Elversberg", 2022, 3, "3. Liga", "official_final_table", "https://www.dfb.de/ePaper/DFB-Saisonreport-3-Liga-202223/13/"),
    ("BE", "RAAL La Louvière", 2021, 4, "Division 2 ACFF", "official_club_season_history", "https://www.raal.be/d2-waremme-raal-0-6/"),
    ("BE", "RAAL La Louvière", 2022, 3, "Nationale 1", "official_club_season_history", "https://www.raal.be/wp-content/uploads/2023/05/Presentation.pdf#page=8"),
    ("BE", "RAAL La Louvière", 2023, 3, "Nationale 1", "official_group_assignment", "https://www.raal.be/le-nouveau-visage-de-la-n1/"),
    ("SC", "Falkirk", 2021, 3, "Scottish League One", "official_final_table", "https://spfl.co.uk/league/league-one/archive/358"),
    ("SC", "Falkirk", 2022, 3, "Scottish League One", "official_final_table", "https://clublogin.spfl.co.uk/league/league-one/archive/368"),
    ("SC", "Falkirk", 2023, 3, "Scottish League One", "official_final_table", "https://spfl.co.uk/league/league-one/archive/375"),
    ("IL", "Ironi Tiberias", 2021, 3, "Liga Alef", "official_club_season_history", "https://www.football.org.il/en/files/dohot/%D7%93%D7%95%D7%97%20%D7%AA%D7%99%D7%90%D7%95%D7%A8%20%D7%98%D7%91%D7%A8%D7%99%D7%94%20%D7%A4%D7%A2%D7%99%D7%9C%D7%95%D7%AA%20%D7%9C%D7%AA%D7%A7%D7%95%D7%A4%D7%94%206.21-5.22.pdf#page=1"),
)


def evidence(country, division, name, years, cutoff, existing_path):
    if division != 1:
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (TypeError, ValueError):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier, league=league,
              source_type=kind, source_url=url, reviewed_date=REVIEWED,
              admission_use=False)
         for c, club, year, tier, league, kind, url in RECORDS
         if country == c and name == club and year in years and year not in known),
        key=lambda row: row["season_start"])
