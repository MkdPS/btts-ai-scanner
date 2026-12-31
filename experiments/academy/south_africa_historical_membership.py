"""South African documentary-only review, no inheritance from purchased licences."""
from datetime import date
from . import documentary_membership_review

REVIEWED = "2026-12-31"
KRUGER = "https://www.krugerunited.co.za/club/history.php"
MILFORD = "https://milfordfc.com/history/"
SIWELELE = "https://siwelele.com/wp-content/uploads/2025/12/Siwe-Xpress-NovDec2025.pdf#page=5"
SALE = "https://supersport.com/hereforher/news/9f225bc1-06fa-4082-8de2-cfaa2dd457b7/supersport-statement-on-supersport-united-sale"
ALIASES = {
    "Kruger United": set(), "Richards Bay": {"Richard's Bay FC"},
    "Milford FC": set(), "Siwelele": {"Siwelele FC"},
    "Durban City": {"Maritzburg United"},
}
IDENTITY = {
    "Kruger United": [KRUGER, "https://www.sowetan.co.za/sport/2026-05-04-heres-what-you-need-to-know-about-newly-promoted-psl-side-kruger/"],
    "Milford FC": [MILFORD, "https://milfordfc.com/when-milford-fc-bought-the-status-of-uthongathi-fc/"],
    "Siwelele": [SIWELELE, SALE],
    "Durban City": ["https://maritzburgunited.co.za/240814-club-statement.htm",
                    "https://www.sabcsport.com/soccer/news/farook-kadodia-confirms-maritzburg-united-name-change-to-durban-city"],
}
LOWER = {
    ("Kruger United", 2023): ("Kruger United FC", KRUGER, "official_club_season_history"),
    # Secondary table; original linked Diski Zone archive no longer renders
    # its 2021/22 data. Club history corroborates long-standing lower-tier status.
    ("Milford FC", 2021): ("Milford FC", "https://en.wikipedia.org/wiki/2021%E2%80%9322_SAFA_Second_Division",
                          "secondary_documentary_table"),
    ("Milford FC", 2022): ("Milford FC", MILFORD, "official_club_season_history"),
}
GAPS = {
    "Kruger United": ((2021, 2022), "pre_2023_franchise_amateur_predecessor_tier_unverified", KRUGER),
    "Siwelele": ((2021, 2022, 2023, 2024), "pre_2025_launch_do_not_inherit_supersport_or_celtic_results", SIWELELE),
}


def review(history, country, division, name, years, cutoff, existing_path):
    return documentary_membership_review.review(history, country, division, name, years, cutoff, existing_path,
        target_country="ZA", aliases_by_name=ALIASES, identity_by_name=IDENTITY,
        lower_records=LOWER, reviewed=REVIEWED, lower_league="SAFA Second Division (ABC Motsepe League)")


def foundation_notes(country, division, name, years, cutoff):
    if (country, division) != ("ZA", 1) or name not in GAPS:
        return []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return []
    except (ValueError, TypeError):
        return []
    missing, reason, source = GAPS[name]
    return [dict(season_start=y, reason=reason, source_url=source,
                 reviewed_date=REVIEWED, admission_use=False)
            for y in missing if y in years]
