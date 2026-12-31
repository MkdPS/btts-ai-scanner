"""Two specifically approved AFC TOP3 exceptions; never a general TOP rule."""
import hashlib
import json
from datetime import date
from . import saudi_remaining_review, china_continental_review

REF = "user_approved_al_ittihad_shandong_top3_2026-12-31"
DATE = "2026-12-31"
YEARS = list(range(2021, 2026))
APPROVED = {
    ("SA", "Al Ittihad"): ("l_0Lpz1f", "t_4BG5Jn", "2026/2027"),
    ("CN", "Shandong Taishan"): ("l_20pNSc", "t_498hvg", "2026"),
}


def load(root):
    return {"saudi": saudi_remaining_review.load(root),
            "china": china_continental_review.load(root)}


def verify(d, registry, cutoff):
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(DATE):
            return None
        decision = d["recorded_decision"]
        key = (d["country"], decision["club"])
        binding = APPROVED.get(key)
        if (not binding or d["division"] != 1
                or decision["country"] != key[0] or decision["division"] != 1
                or decision["decision_reference"] != REF or decision["decision_date"] != DATE
                or decision["validation_basis"] != "user_expert"
                or decision["status"] != "user_approved" or decision["top"] != 3
                or decision["expert_classification"] != "TOP3"
                or decision["historical_exception"] is not True
                or (decision["league_id"], decision["team_id"], decision["season"]) != binding
                or d["user_approved_level"] != "TOP3"
                or d["user_expert_validation"] != {k: decision[k] for k in (
                    "expert_classification", "decision_date", "decision_reference", "league_id", "team_id", "season")}
                or d["expected_seasons"] != YEARS or d["verified_d1_membership_years"] != YEARS
                or d["continuous_d1_five_seasons"] is not True
                or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"] != YEARS
                or d["documented_other_division_years"] or d["division_transition_observations"]
                or d["european_qualification_coverage"]):
            return None
        if key[0] == "SA":
            original = registry["saudi"]
            archive = original["review"]
            entries = original["entries"]
            if (archive != saudi_remaining_review.expected_archive()
                    or entries["schema"] != "academy-saudi-ordinary-review-v1"
                    or entries["production_activation"] is not False
                    or entries["review_date"] != saudi_remaining_review.DATE
                    or hashlib.sha256(json.dumps(entries["edition_entries"], sort_keys=True,
                        separators=(",", ":"), ensure_ascii=False).encode()).hexdigest() != saudi_remaining_review.ENTRY_DIGEST):
                return None
            source = saudi_remaining_review.ARCHIVE
        else:
            archive = registry["china"]
            if archive != china_continental_review.expected_archive():
                return None
            source = china_continental_review.ARCHIVE
        rows = [r for r in archive["clubs"] if r["club"] == key[1]]
        if len(rows) != 1:
            return None
        r = rows[0]
        if (r["classification"] is not None
                or (r["league_id"], r["team_id"], r["season"]) != binding):
            return None
        finals = sorted([v for v in d["official_final_observations"] + d["secondary_final_observations"]
                         if v["season"] in YEARS], key=lambda v: v["season"])
        if (any(v["stage"] != "overall_final" for v in finals)
                or [[v["season"], v["rank"]] for v in finals] != r["five_year_ranks"]):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True], key=lambda v: v["season_start"])
        if [[v["season_start"], v["rank_min"], v["rank_max"], v["eur_m"]] for v in market] != r["market_comparisons"]:
            return None
        campaigns = sorted([[v["season_start"], v["competition"], v["status"], v["source_url"]]
                            for v in d["sporting_context_observations"]])
        if campaigns != r.get("imported_campaigns", []):
            return None
        return dict(club=key[1], country=key[0], division=1, level="TOP3", seasons=YEARS,
                    provider_league_id=binding[0], provider_team_id=binding[1], season=binding[2],
                    review_date=DATE, review_basis=REF, archive=source, scope="club_structural_only",
                    decision_authority="explicit_user_approval", historical_exception=True,
                    five_year_ranks=r["five_year_ranks"], market_comparisons=r["market_comparisons"],
                    older_history=r["older_history"], continental_entries=r["continental_entries"],
                    verified_d1_membership_years=YEARS)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
