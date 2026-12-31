"""Documentary-only alias review for eight current D1 clubs across four countries.

Reuses the validated disjoint D1/D2 archive pairs. Does not extend the
production alias crosswalk or change ranks, TOP levels or admission.
Iraklis Thessaloniki is explicitly distinct from Iraklis Larissas.
"""
from . import documentary_membership_review

REVIEWED = "2026-12-31"
ALIASES = {
    "PT": {"Académico Viseu": {"Académico de Viseu FC"}, "Alverca": {"FC Alverca"}},
    "NL": {"FC Groningen": {"Groningen"}, "Excelsior": {"SBV Excelsior"}},
    "DK": {"Lyngby": {"Lyngby BK"}, "Sønderjyske": {"Sønderjyske Fodbold"}},
    "GR": {"Kifisia FC": {"AE Kifisias"}, "Iraklis": {"Iraklis Thessaloniki"}},
}
IDENTITY = {
    "Académico Viseu": ["https://www.ligaportugal.pt/equipa/60/academico"],
    "Alverca": ["https://www.fpf.pt/pt/DownloadDocument.ashx?id=19025#page=1"],
    "FC Groningen": ["https://eredivisie.nl/competitie/clubs/fc-groningen/"],
    "Excelsior": ["https://www.knvb.nl/downloads/bestand/29880/f04overzichtpublicatiejaarverslagen20242025#page=1",
                  "https://eredivisie.nl/competitie/clubs/excelsior/"],
    "Lyngby": ["https://www.dbusjaelland.dk/resultater/kamp/556139_506118/kampinfo"],
    "Sønderjyske": ["https://www.dbusjaelland.dk/resultater/kamp/556139_506118/kampinfo"],
    "Kifisia FC": ["https://www.transfermarkt.co.uk/ae-kifisias/datenfakten/verein/30120",
                   "https://editorial.uefa.com/resources/02a2-2004c8d438c3-b03724f6d21e-1000/uefa_european_football_directory_2025-26_march_edition.pdf.pdf#page=25"],
    "Iraklis": ["https://datencenter.dfb.de/vereine/1246",
                "https://en.wikipedia.org/wiki/Iraklis_F.C._%28Thessaloniki%29"],
}
LOWER = {
    ("Alverca", 2021): ("Alverca SAD", "https://www.fpf.pt/pt/DownloadDocument.ashx?id=19025#page=1", "official_group_assignment"),
    ("Alverca", 2022): ("FC Alverca SAD", "https://www.fpf.pt/pt/DownloadDocument.ashx?id=23980#page=34", "official_match_record"),
    ("Alverca", 2023): ("FC Alverca SAD", "https://www.fpf.pt/pt/DownloadDocument.ashx?id=26877#page=2", "official_match_record"),
}


def review(history, country, division, name, years, cutoff, existing_path):
    if country not in ALIASES:
        return [], []
    return documentary_membership_review.review(
        history, country, division, name, years, cutoff, existing_path,
        target_country=country, aliases_by_name=ALIASES[country],
        identity_by_name=IDENTITY, lower_records=LOWER if country == "PT" else {},
        reviewed=REVIEWED, lower_league="Liga 3")
