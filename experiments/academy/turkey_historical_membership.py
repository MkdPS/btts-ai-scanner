"""Turkish documentary-only paths: reuse federation tables and add six tier-3 memberships.

TFF 2. Lig is the third tier, distinct from TFF 1. Lig (second tier).
Erzurumspor FK (TFF club 4123, formerly BB Erzurumspor) is not the club 17.
"""
from . import documentary_membership_review

REVIEWED = "2026-12-31"
ALIASES = {
    "Rizespor": {"Çaykur Rizespor"},
    "Kocaelispor": set(),
    "Çorum FK": set(),
    "Amed Sportif": {"Amed Sportif Faaliyetler"},
    # The existing TFF D2 archive abbreviates the professional club to Erzurumspor.
    "Erzurumspor FK": {"Erzurumspor"},
}
IDENTITY = {
    "Erzurumspor FK": [
        "https://www.tff.org/default.aspx?kulupID=4123&pageID=438",
        "https://erzurumsporfk.org/2025/09/01/kulup-baskanimiz-ahmet-dalin-tesekkur-mesaji/",
    ],
}
LOWER = {
    ("Çorum FK", 2021): ("ÇORUM FK", "https://www.tff.org/Default.aspx?grupID=1994&pageID=1579"),
    ("Amed Sportif", 2021): ("AMED SPORTİF FAALİYETLER", "https://www.tff.org/Default.aspx?hafta=36&pageId=1579"),
    ("Çorum FK", 2022): ("ÇORUM FK", "https://www.tff.org/Default.aspx?grupID=2233&hafta=23&pageID=1632"),
    ("Amed Sportif", 2022): ("AMED SPORTİF FAALİYETLER", "https://www.tff.org/Default.aspx?grupID=2233&hafta=23&pageID=1632"),
    ("Kocaelispor", 2022): ("KOCAELİSPOR", "https://www.tff.org/Default.aspx?grupID=2234&hafta=38&pageID=1632"),
    ("Amed Sportif", 2023): ("AMED SPORTİF FAALİYETLER", "https://www.tff.org/Default.aspx?grupID=2441&hafta=37&pageID=1650"),
}


def review(history, country, division, name, years, cutoff, existing_path):
    return documentary_membership_review.review(history, country, division, name, years, cutoff, existing_path,
        target_country="TR", aliases_by_name=ALIASES, identity_by_name=IDENTITY,
        lower_records=LOWER, reviewed=REVIEWED, lower_league="TFF 2. Lig")
