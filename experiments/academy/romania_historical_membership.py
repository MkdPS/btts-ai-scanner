"""Romanian documentary paths: reuse archived D1/D2 tables, fill three D3 gaps.

Aliases are scoped to this documentary review, not the strict classifier.
Dinamo 1948 is not CS Dinamo București (a separate D2 club in 2025/26).
"""
from datetime import date
from . import division_transition_evidence as transitions

REVIEWED = "2026-12-31"
ALIASES = {
    "Oţelul Galați": {"ACS Suporter C. Oțelul Galați"},
    "Voluntari": {"SC FC Voluntari SA"},
    "Dinamo Bucureşti": {"FC Dinamo 1948", "SC Dinamo 1948 SA (București)"},
    "Argeș": {"ACS Campionii FC Argeș"},
    "Petrolul 52": {"ACS Petrolul 52 Ploiești"},
    "Universitatea Cluj": {"AS FC Universitatea Cluj"},
    "Csikszereda": {"AFK Csíkszereda (Mierc. Ciuc)"},
    "Corvinul Hunedoara": {"CS Corvinul 1921 Hunedoara"},
}
IDENTITY = {
    "Dinamo Bucureşti": ["https://www.rwm.ro/", "https://liga2.prosport.ro/?p=19356010"],
    "Corvinul Hunedoara": ["https://www.frf.ro/wp-content/uploads/2023/07/Aviz-Asociatia-Club-Sportiv-FC-Corvinul-Hunedoara-1921.pdf#page=1"],
}
D3_2021 = "https://www.frf.ro/recomandate/informare-privind-solutionarea-cererilor-de-acordare-a-certificatului-pentru-participarea-in-liga-2-2/"
D3_2022 = "https://www.frf.ro/competitii/competitii-masculin/liga-3/liga-2-casa-pariurilor-cele-5-formatii-promovate-azi-22-de-goluri-si-peste-30-000-de-fani-la-returul-barajelor/"
LOWER = {
    ("Oţelul Galați", 2021): ("Asociaţia Clubul Sportiv Suporter Club Oţelul Galaţi", D3_2021),
    ("Corvinul Hunedoara", 2021): ("Club Sportiv Corvinul 1921 Hunedoara (Club Sportiv Hunedoara)", D3_2021),
    ("Corvinul Hunedoara", 2022): ("Corvinul Hunedoara", D3_2022),
}


def review(history, country, division, name, years, cutoff, existing_path):
    """Return (reused archive memberships, new official lower-tier memberships).

    Only a unique positive entry in validated, disjoint D1/D2 tables is
    reused. A lower-tier year requires actual federation evidence, never
    simply absence from higher divisions. Ambiguous aliases fail closed.
    """
    if (country, division) != ("RO", 1) or name not in ALIASES:
        return [], []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return [], []
    except (TypeError, ValueError):
        return [], []
    known = {row["season_start"] for row in existing_path}
    aliases = ALIASES[name] | {name}
    reused, lower = [], []
    for year in sorted(set(years) & transitions.EXPECTED["RO"].keys()):
        a, b = (transitions._table(history, country, tier, year, cutoff) for tier in (1, 2))
        if not a or not b or a[0] & b[0]:
            continue
        hits = (a[0] | b[0]) & aliases
        if len(hits) > 1:
            return [], []
        if year in known:
            continue
        identity = IDENTITY.get(name, [])
        if hits:
            path = transitions.membership_path(history, country, aliases, [year], cutoff)
            if len(path) != 1:
                return [], []
            reused.append(dict(path[0], admission_use=False, documentary_alias_review_date=REVIEWED,
                               identity_source_urls=list(identity)))
        elif (name, year) in LOWER:
            historical, url = LOWER[(name, year)]
            lower.append(dict(season_start=year, division=3, league="Liga III",
                              historical_name=historical, source_url=url,
                              source_type="official_federation_season_report",
                              reviewed_date=REVIEWED, identity_source_urls=list(identity),
                              admission_use=False))
    return reused, lower
