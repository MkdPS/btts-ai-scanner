"""Chinese calendar-year documentary division coverage, not certification.

Reuse validated D1 archive observations (both final table and market roster).
Only missing lower-tier years are newly recorded, with explicit name-change
evidence. The CFA Member Association Champions League is amateur tier 4.
No equivalence of lower-tier ranks or valuation is asserted.
"""
from datetime import date

REVIEWED = "2026-12-31"
SOURCES = {
    2021: "https://www.rsssf.org/tablesc/china2021.html",
    2022: "https://www.rsssf.org/tablesc/china2022.html",
    2023: "https://rsssf.org/tablesc/china2023.html",
    2024: "https://www.rsssf.org/tablesc/china2024.html",
    2025: "https://www.rsssf.org/tablesc/china2025.html",
}
IDENTITY = {
    "Qingdao West Coast": ("https://www.thecfa.cn/qttz/20230308/32363.html",),
    "Shenzhen Peng City": ("https://www.thecfa.cn/lstz/20240206/33699.html",),
    "Liaoning Tieren": ("https://www.thecfa.cn/lstz/20240206/33697.html",),
    "Dalian Yingbo": ("https://www.thecfa.cn/qttz/20230321/32438.html",
                      "https://www.thecfa.cn/lstz/20240129/33637.html"),
    "Yunnan Yukun": ("https://www.thecfa.cn/qttz/20230321/32437.html",),
}
# Current exact observed name and historical name retained separately.
GROUPS = (
    (2021, 2, "secondary_final_table", SOURCES[2021], (
        ("Wuhan Three Towns", "Wuhan Three Towns"), ("Zhejiang", "Zhejiang FC"),
        ("Chengdu Rongcheng", "Chengdu Rongcheng"), ("Shenzhen Peng City", "Sichuan Jiuniu"),
        ("Liaoning Tieren", "Liaoning Shenyang Urban"))),
    (2021, 3, "official_season_report", "https://www.thecfa.cn/zyls1/20211209/30172.html", (
        ("Qingdao Hainiu", "Qingdao Hainiu"), ("Qingdao West Coast", "Qingdao Youth Island"))),
    (2021, 4, "official_group_assignment", "https://www.thecfa.cn/lstz/20211112/30112.html", (
        ("Yunnan Yukun", "Yunnan Yukun Steel"),)),
    (2022, 2, "secondary_final_table", SOURCES[2022], (
        ("Qingdao Hainiu", "Qingdao Hainiu"), ("Qingdao West Coast", "Qingdao Youth Island"),
        ("Shenzhen Peng City", "Sichuan Jiuniu"), ("Liaoning Tieren", "Liaoning Shenyang Urban"))),
    (2022, 4, "official_group_assignment", "https://www.thecfa.cn/xhxw/20220929/31749.html", (
        ("Chongqing Tonglianglong", "Chongqing Tonglianglong"),
        ("Dalian Yingbo", "Dalian Duxing"), ("Yunnan Yukun", "Yuxi Yukun Steel"))),
    (2023, 2, "secondary_final_table", SOURCES[2023], (
        ("Qingdao West Coast", "Qingdao West Coast"), ("Shenzhen Peng City", "Sichuan Jiuniu"),
        ("Liaoning Tieren", "Liaoning Shenyang Urban"))),
    (2023, 3, "secondary_season_summary", "https://www.rsssf.org/tablesc/chinalowchamp.html", (
        ("Chongqing Tonglianglong", "Chongqing Tongliang Long"),
        ("Dalian Yingbo", "Dalian Zhixing"), ("Yunnan Yukun", "Yunnan Yukun"))),
    (2024, 2, "secondary_final_table", SOURCES[2024], (
        ("Yunnan Yukun", "Yunnan Yukun"), ("Dalian Yingbo", "Dalian Yingbo"),
        ("Liaoning Tieren", "Liaoning Tieren"), ("Chongqing Tonglianglong", "Chongqing Tonglianglong"))),
    (2025, 2, "secondary_final_table", SOURCES[2025], (
        ("Liaoning Tieren", "Liaoning Tieren"), ("Chongqing Tonglianglong", "Chongqing Tonglianglong"))),
)
LEAGUES = {2: "China League One", 3: "China League Two", 4: "CFA Member Association Champions League"}
# A local amateur league without established national tier, or a late-year
# foundation, must not be assigned a national division.
FOUNDATION_NOTES = {
    "Chongqing Tonglianglong": ("local_amateur_league_national_tier_unknown",
        "https://www.cq.gov.cn/ywdt/jrcq/202512/t20251231_15281212.html"),
    "Dalian Yingbo": ("founded_2021_12_24_registered_cfa_2022_02",
        "https://www.sennferrero.com/wp-content/uploads/2025/10/Dalian-Yingbo-Football-Club.pdf#page=6"),
}


def valid_cutoff(cutoff):
    try:
        return date.fromisoformat(cutoff) >= date.fromisoformat(REVIEWED)
    except (TypeError, ValueError):
        return False


def archived_d1_membership(d, cutoff):
    """Reuse, not re-collect, already validated D1 membership years."""
    if (d.get("country"), d.get("division")) != ("CN", 1) or not valid_cutoff(cutoff):
        return []
    years = set(d.get("verified_d1_membership_years", [])) & set(d.get("expected_seasons", []))
    result = []
    for year in sorted(years):
        matches = [r for r in d.get("official_final_observations", []) + d.get("secondary_final_observations", [])
                   if r["season"] == year]
        if len(matches) != 1:
            continue
        r = matches[0]
        if not r.get("source_url") or not r.get("reviewed_date") or r["reviewed_date"] > cutoff:
            continue
        result.append(dict(season_start=year, division=1, league="Chinese Super League",
                           source_url=r["source_url"], source_type="previously_validated_final_and_market_roster",
                           archive=r.get("archive"), reviewed_date=r["reviewed_date"], admission_use=False))
    return result


def evidence(country, division, name, years, cutoff, existing_path):
    if (country, division) != ("CN", 1) or not valid_cutoff(cutoff):
        return []
    known = {row["season_start"] for row in existing_path}
    return sorted(
        (dict(season_start=year, division=tier, league=LEAGUES[tier], historical_name=historical,
              source_type=kind, source_url=url, identity_source_urls=list(IDENTITY.get(name, ())),
              reviewed_date=REVIEWED, admission_use=False)
         for year, tier, kind, url, clubs in GROUPS
         for current, historical in clubs
         if current == name and year in years and year not in known),
        key=lambda row: row["season_start"])


def foundation_notes(country, division, name, years, cutoff):
    if (country, division) != ("CN", 1) or not valid_cutoff(cutoff) or 2021 not in years or name not in FOUNDATION_NOTES:
        return []
    reason, url = FOUNDATION_NOTES[name]
    return [dict(season_start=2021, reason=reason, source_url=url, reviewed_date=REVIEWED,
                 admission_use=False)]
