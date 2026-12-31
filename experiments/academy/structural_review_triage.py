"""Read-only prioritisation of existing structural review evidence.

No reclassification, match eligibility, or approval is inferred from counts.
For D2 only, a documented prior D1 season or playoff is a positive reason
why the existing conservative automatic HORS_TOP gate cannot be used.
"""
from datetime import date

REVIEWED = "2026-12-31"
YEARS = set(range(2021, 2026))
# Only the four current D2 dossiers that meet the recent sporting and
# valuation conditions need this independent older-history check.
OLDER_BLOCKERS = {
    ("DE", "Hannover 96"): (2017, 1, "prior_d1_membership", "https://www.fc-erzgebirge.de/fileadmin/user_upload/202021/veilchenecho/24_ST_6_3_2021_Hannover.pdf#page=13"),
    ("EN", "Stoke City"): (2017, 1, "prior_d1_membership", "https://find-and-update.company-information.service.gov.uk/company/05807776/filing-history/MzI1MjIzNzU2NGFkaXF6a2N4/document#page=4"),
    ("EN", "Swansea City"): (2017, 1, "prior_d1_membership", "https://find-and-update.company-information.service.gov.uk/company/00123414/filing-history/MzIzMjg2MzU2MGFkaXF6a2N4/document#page=3"),
    ("FR", "Grenoble"): (2020, 2, "prior_promotion_playoff", "https://fr.wikipedia.org/wiki/Saison_2020-2021_du_Grenoble_Foot_38"),
}
ZONES = {"outside_nominal_promotion_ranks", "nominal_direct_promotion_rank", "nominal_playoff_rank", "conditional_promotion_rank_gap_unverified"}


def _complete(rows):
    return len(rows) == 5 and {r.get("season_start") for r in rows} == YEARS


def _market(r):
    m = r.get("market_rank")
    return (isinstance(m, list) and len(m) == 2 and
            all(type(v) is int for v in m) and 1 <= m[0] <= m[1])


def triage(row, d2, cutoff):
    result = dict(status="insufficient_evidence", admission_use=False)
    facts = (row.get("archived_review_facts") or {}).get("seasons", [])
    division = row.get("division")
    if (not _complete(facts) or any(r.get("division") != division or
            r.get("final_stage") != "overall_final" or type(r.get("final_rank")) is not int
            or r["final_rank"] < 1 or not _market(r) for r in facts)):
        return result
    top4 = sum(r["final_rank"] <= 4 for r in facts)
    market = sum(r["market_rank"][1] <= 4 for r in facts)
    result.update(final_top_four_years=top4, market_top_four_years=market)
    if division == 1:
        result["status"] = "structural_exception_decision_required"
        result["strong_exception_review_candidate"] = top4 >= 3 and market >= 4
        return result
    if division != 2:
        return result
    seasons = (d2 or {}).get("seasons", [])
    if not _complete(seasons):
        return result
    recent = {r["season_start"]: r for r in facts}
    if any(r.get("division") != 2 or r.get("nominal_promotion_zone") not in ZONES
           or r.get("market_rank") != recent[r["season_start"]]["market_rank"]
           or r.get("final_rank") != recent[r["season_start"]]["final_rank"]
           for r in seasons):
        return result
    playoff = sorted(r["season_start"] for r in seasons
                     if r["nominal_promotion_zone"] != "outside_nominal_promotion_ranks")
    # Market range crossing rank 4 cannot be treated as definitely outside.
    market_not_outside = sorted(r["season_start"] for r in facts if r["market_rank"][0] <= 4)
    result.update(nominal_promotion_zone_years=playoff, market_not_proven_outside_top_four_years=market_not_outside)
    if playoff or market_not_outside:
        result["status"] = "automatic_d2_rule_recent_condition_failed"
        return result
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return result
    except (ValueError, TypeError):
        return result
    blocker = OLDER_BLOCKERS.get((row.get("country"), row.get("club")))
    if blocker:
        year, tier, reason, source = blocker
        result.update(status="automatic_d2_rule_historical_hold", historical_blocker=dict(
            season_start=year, division=tier, reason=reason, source_url=source,
            reviewed_date=REVIEWED, admission_use=False))
    else:
        result["status"] = "older_history_verification_required"
    return result
