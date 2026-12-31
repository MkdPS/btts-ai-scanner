"""Five explicit D1 decisions, scoped to the named provider identities."""
from datetime import date
import hashlib
import json
from . import afc_user_top3_exceptions, uae_top_review, china_continental_review, saudi_remaining_review

REF = "user_approved_five_d1_reviews_2026-12-31"
DATE = "2026-12-31"
YEARS = list(range(2021, 2026))
SPECS = {(r["country"], r["club"]): r for r in [{"country":"AE","club":"Al Jazira","division":1,"level":"HORS_TOP","league_id":"l_0aEfof","team_id":"t_1TNOYL","season":"2026/2027","five_year_ranks":[[2021,4],[2022,5],[2023,8],[2024,7],[2025,4]],"market_comparisons":[[2021,7,7,21.51],[2022,5,5,25.84],[2023,7,7,25.82],[2024,6,6,33.21],[2025,1,1,49.08]],"historical_exception":False},{"country":"CN","club":"Beijing Guoan","division":1,"level":"TOP4","league_id":"l_20pNSc","team_id":"t_04DXRm","season":"2026","five_year_ranks":[[2021,5],[2022,7],[2023,6],[2024,4],[2025,4]],"market_comparisons":[[2021,2,2,33.73],[2022,8,8,9.15],[2023,2,2,29.25],[2024,8,8,11.31],[2025,3,3,14.01]],"historical_exception":True},{"country":"CN","club":"Shanghai Shenhua","division":1,"level":"TOP4","league_id":"l_20pNSc","team_id":"t_2pSgPK","season":"2026","five_year_ranks":[[2021,9],[2022,10],[2023,5],[2024,2],[2025,2]],"market_comparisons":[[2021,7,7,14.83],[2022,4,4,13.98],[2023,5,5,15.48],[2024,4,4,13.98],[2025,5,5,12.43]],"historical_exception":True},{"country":"RO","club":"Rapid Bucureşti","division":1,"level":"HORS_TOP","league_id":"l_0kSJLz","team_id":"t_1zLfCo","season":"2026/2027","five_year_ranks":[[2021,9],[2022,5],[2023,6],[2024,5],[2025,5]],"market_comparisons":[[2021,7,7,12.86],[2022,5,5,19.05],[2023,2,2,30.05],[2024,3,3,37],[2025,4,4,32.43]],"historical_exception":False},{"country":"SA","club":"Al Shabab","division":1,"level":"HORS_TOP","league_id":"l_0Lpz1f","team_id":"t_2gdTKw","season":"2026/2027","five_year_ranks":[[2021,4],[2022,4],[2023,8],[2024,6],[2025,13]],"market_comparisons":[[2021,3,3,38],[2022,4,4,47.58],[2023,6,6,56.63],[2024,6,6,65.15],[2025,8,8,40.67]],"historical_exception":False}]}


def load(root):
    return {**afc_user_top3_exceptions.load(root), "uae": uae_top_review.load(root)}


def _entry_digest(entries):
    return hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def verify(d, registry, cutoff, *, top):
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(DATE):
            return None
        decision = d["recorded_decision"]
        country, club = d["country"], decision["club"]
        r = SPECS[(country, club)]
        level = r["level"]
        if top != (level == "TOP4"):
            return None
        binding = (r["league_id"], r["team_id"], r["season"])
        if (d["division"] != 1 or decision["country"] != country or decision["division"] != 1
                or decision["decision_reference"] != REF or decision["decision_date"] != DATE
                or decision["validation_basis"] != "user_expert"
                or decision["status"] != ("user_approved" if top else "user_approved_non_top")
                or decision["top"] != (4 if top else None)
                or decision["expert_classification"] != level
                or decision["historical_exception"] is not r["historical_exception"]
                or (decision["league_id"], decision["team_id"], decision["season"]) != binding
                or d["user_approved_level"] != (level if top else None)
                or d["user_expert_validation"] != {k: decision[k] for k in (
                    "expert_classification", "decision_date", "decision_reference", "league_id", "team_id", "season")}
                or d["expected_seasons"] != YEARS or d["verified_d1_membership_years"] != YEARS
                or d["continuous_d1_five_seasons"] is not True
                or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"] != YEARS
                or d["documented_other_division_years"] or d["division_transition_observations"]):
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
        q = d["european_qualification_coverage"]
        campaigns = sorted([[v["season_start"], v["competition"], v["status"], v["source_url"]]
                            for v in d["sporting_context_observations"]])
        evidence = {}
        if country == "RO":
            if ([v["season_start"] for v in q] != YEARS
                    or any(v["listed_qualified"] is not False for v in q)
                    or any(v[1] in ("UCL", "UEL", "UECL") and v[2] != "documented_nonparticipation"
                           for v in campaigns)):
                return None
            evidence = dict(archive="docs/european-qualification-country-lists-2026-12-27.json",
                            listed_qualified_years=[])
        else:
            if q:
                return None
            if country == "CN":
                archive = registry["china"]
                if archive != china_continental_review.expected_archive() or campaigns:
                    return None
                path = china_continental_review.ARCHIVE
            elif country == "SA":
                original = registry["saudi"]
                archive, entries = original["review"], original["entries"]
                if (archive != saudi_remaining_review.expected_archive()
                        or entries["schema"] != "academy-saudi-ordinary-review-v1"
                        or entries["production_activation"] is not False
                        or entries["review_date"] != saudi_remaining_review.DATE
                        or _entry_digest(entries["edition_entries"]) != saudi_remaining_review.ENTRY_DIGEST):
                    return None
                path = saudi_remaining_review.ARCHIVE
            elif country == "AE":
                original = registry["uae"]
                archive, entries = original["review"], original["entries"]
                if (archive != uae_top_review.expected_archive()
                        or entries["schema"] != "academy-uae-afc-review-v1"
                        or entries["production_activation"] is not False
                        or entries["review_date"] != uae_top_review.DATE
                        or _entry_digest(entries["edition_entries"]) != uae_top_review.ENTRY_DIGEST):
                    return None
                path = uae_top_review.ARCHIVE
            else:
                return None
            matches = [v for v in archive["clubs"] if v["club"] == club]
            if len(matches) != 1:
                return None
            v = matches[0]
            if (v.get("classification", v.get("level")) is not None
                    or (v.get("league_id", v.get("provider_league_id")),
                        v.get("team_id", v.get("provider_team_id")), v["season"]) != binding
                    or v["five_year_ranks"] != r["five_year_ranks"]
                    or v["market_comparisons"] != r["market_comparisons"]):
                return None
            if country == "SA" and campaigns != v["imported_campaigns"]:
                return None
            evidence = dict(archive=path, continental_entries=v["continental_entries"])
            for name in ("older_history", "league_title_years", "title_source_url", "additional_context"):
                if name in v:
                    evidence[name] = v[name]
        result = dict(**r, **evidence, review_date=DATE, decision_authority="explicit_user_approval",
                      verified_d1_membership_years=YEARS)
        if top:
            return dict(**result, provider_league_id=binding[0], provider_team_id=binding[1],
                        scope="club_structural_only", review_basis=REF, seasons=YEARS)
        return dict(**result, scope="documented_opponent_only", profile_basis=REF,
                    classification="HORS_TOP", weak_opponent_automatically=False,
                    five_final_ranks=[v[1] for v in r["five_year_ranks"]],
                    five_market_ranks=[v[1:3] for v in r["market_comparisons"]])
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
