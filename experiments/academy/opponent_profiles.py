"""Reviewed ordinary-screen opponents, not a TOP classification or proof of disparity."""
import json
from . import d2_hors_top
from . import south_africa_review, saudi_ordinary_review, south_africa_delegated_review, uae_ordinary_review, china_continental_review, saudi_remaining_review, user_confirmed_five_review

def load(root):
    p=root/"docs/ordinary-opponents-2026-12-27.json"
    data = json.loads(p.read_text()) if p.exists() else {}
    data["d2_hors_top"] = d2_hors_top.load(root)
    data['south_africa_review'] = south_africa_review.load(root)
    data['saudi_ordinary_review'] = saudi_ordinary_review.load(root)
    data['saudi_remaining_review'] = saudi_remaining_review.load(root)
    data['user_confirmed_five_review'] = user_confirmed_five_review.load(root)
    data['uae_ordinary_review'] = uae_ordinary_review.load(root)
    data['china_continental_review'] = china_continental_review.load(root)
    data['south_africa_delegated_review'] = south_africa_delegated_review.load(root)
    return data

AUTO_RULE = "user_approved_automatic_hors_top_2026-12-28"
AUTO_DATE = "2026-12-28"


def automatic_profile(d, policy, cutoff, exact_names):
    """Derive HORS TOP anew each run; identity binding is not a classification."""
    if (not isinstance(policy,dict) or policy.get("decision_date")!=AUTO_DATE
            or policy.get("decision_reference")!=AUTO_RULE or cutoff<AUTO_DATE
            or d.get("automatic_opponent_decision_hold") is not False
            or d.get("recorded_decision") is not None or d.get("user_expert_validation") is not None
            or d.get("certified") or d.get("sporting_context_observations")
            or (d.get("ten_year_official_final_recurrence") or {}).get("top_four",0)>=4):
        return None
    years=d["expected_seasons"]
    bindings=policy.get("bindings",[])
    matches=[r for r in bindings if (r.get("country"),r.get("division"))==(d["country"],d["division"])
             and r.get("club") in exact_names]
    if len(matches)!=1:
        return None
    binding=matches[0]
    # New identity reviews are prospective, not backdated to policy adoption.
    from .structural_dossiers_v3 import valid_date
    reviewed = binding.get("review_date", AUTO_DATE)
    if not valid_date(reviewed) or not AUTO_DATE <= reviewed <= cutoff:
        return None
    identity=(binding.get("league_id"),binding.get("team_id"),binding.get("season"))
    if (not all(isinstance(v,str) and v for v in identity)
            or identity[2]!=f"{years[-1]+1}/{years[-1]+2}"
            or sum((r.get("league_id"),r.get("team_id"),r.get("season"))==identity for r in bindings)!=1):
        return None
    finals=sorted(d["official_final_observations"]+d["secondary_final_observations"],key=lambda r:r["season"])
    finals=[r for r in finals if r["season"] in years]
    market=sorted([r for r in d["season_market_comparisons"]
        if r.get("effective_date") is None and r.get("historical_roster_matches_archive") is True],
        key=lambda r:r["season_start"])
    q=d["european_qualification_coverage"]
    if ([r["season"] for r in finals]!=years or [r["season_start"] for r in market]!=years
            or [r["season_start"] for r in q]!=years
            or any(type(r.get("rank")) is not int or r["rank"]<=4 for r in finals)
            or any(type(r.get("rank_min")) is not int or type(r.get("rank_max")) is not int
                   or not 4<r["rank_min"]<=r["rank_max"]<=r.get("comparison_clubs",0) for r in market)
            or any(r.get("listed_qualified") is not False for r in q)):
        return None
    return binding | dict(scope="documented_opponent_only",classification="HORS_TOP",
        profile_basis=AUTO_RULE,review_date=reviewed,
        five_final_ranks=[r["rank"] for r in finals],
        five_market_ranks=[[r["rank_min"],r["rank_max"]] for r in market],
        listed_qualified_years=[],weak_opponent_automatically=False)


def verify(d, registry, cutoff):
    from .structural_dossiers_v3 import names
    if d["division"] == 2:
        return d2_hors_top.verify(d,registry.get("d2_hors_top",{}),cutoff)
    if (registry.get("schema")!="academy-ordinary-opponents-v1"
        or registry.get("review_date")!="2026-12-27" or cutoff<"2026-12-27"
        or d["division"]!=1 or d["expected_seasons"]!=list(range(2021,2026))
        or d["user_approved_level"] is not None or not d["final_rank_market_review_ready"]):
        return None
    if (d.get("recorded_decision") or {}).get("decision_reference") == user_confirmed_five_review.REF:
        return user_confirmed_five_review.verify(d, registry.get("user_confirmed_five_review", {}), cutoff, top=False)
    if (d.get("recorded_decision") or {}).get("decision_reference") == south_africa_review.REF:
        return south_africa_review.verify(d, registry.get("south_africa_review", {}), cutoff, top=False)
    # This separately dated batch requires the exact explicit user decision,
    # including identity; not the automatic no-European-entry policy.
    extra = (registry.get("user_approved_es_de_batch", []) + registry.get("user_approved_es_de_eight_batch", []) + registry.get("user_approved_fr_it_nl_batch", []) + registry.get("user_approved_six_leagues_batch", [])) if cutoff >= "2026-12-28" else []
    if cutoff >= "2026-12-30":
        extra += registry.get("user_approved_at_batch", [])
    rows=[r for r in registry.get("clubs",[])+extra if r.get("country")==d["country"]
          and r.get("club") in names(d["country"],1,d["club"])]
    if not rows:
        if d["country"] == "CN":
            return china_continental_review.verify(d, registry.get("china_continental_review", {}), cutoff, top=False)
        if d["country"] == "ZA":
            return south_africa_delegated_review.verify(d, registry.get("south_africa_delegated_review", {}), registry.get("south_africa_review", {}), cutoff)
        if d["country"] == "AE":
            return uae_ordinary_review.verify(d, registry.get("uae_ordinary_review", {}), cutoff)
        if d["country"] == "SA":
            return (saudi_ordinary_review.verify(d, registry.get("saudi_ordinary_review", {}), cutoff)
                    or saudi_remaining_review.verify(d, registry.get("saudi_remaining_review", {}), cutoff))
        return automatic_profile(d,registry.get("automatic_policy"),cutoff,names(d["country"],1,d["club"]))
    if len(rows)!=1: return None
    r=rows[0]; source=r.get("rank_source")
    if r in extra:
        e=d.get("user_expert_validation") or {}
        decision=d.get("recorded_decision") or {}
        expected_date="2026-12-30" if r.get("profile_basis")=="user_approved_austria_four_2026-12-30" else "2026-12-28"
        if (r.get("review_date")!=expected_date
                or r.get("profile_basis") not in ("user_approved_es_de_fourteen_2026-12-28", "user_approved_es_de_eight_exceptions_2026-12-28", "user_approved_fr_it_nl_nineteen_2026-12-28", "user_approved_six_leagues_twenty_five_2026-12-28", "user_approved_austria_four_2026-12-30")
                or r.get("classification")!="HORS_TOP" or r.get("weak_opponent_automatically") is not False
                or e.get("expert_classification")!="HORS_TOP"
                or e.get("decision_reference")!=r.get("decision_reference")
                or (e.get("league_id"),e.get("team_id"),e.get("season"))!=(r.get("league_id"),r.get("team_id"),r.get("season"))
                or (e.get("decision_reference")!=r.get("profile_basis")
                    and decision.get("reconfirmation_reference")!=r.get("profile_basis"))
                or not d.get("continuous_d1_five_seasons")):
            return None
    if source=="mixed_english" and d["country"]=="EN":
        from .official_final_evidence import recurrence as final_recurrence
        observations=sorted(d["official_final_observations"]+d["secondary_final_observations"],key=lambda x:x["season"])
        recurrence=final_recurrence(observations,d["expected_seasons"])
    elif source in ("official","secondary"):
        recurrence=d[f"{source}_final_recurrence"]
        observations=d[f"{source}_final_observations"]
    else:return None
    ranks=[v["rank"] for v in observations if v["season"] in d["expected_seasons"]]
    market=[[v["rank_min"],v["rank_max"]] for v in d["season_market_comparisons"]
            if v["effective_date"] is None and v["historical_roster_matches_archive"]]
    q=d["european_qualification_coverage"]
    if (not recurrence or recurrence["top_four"]>=4 or ranks!=r["five_final_ranks"]
        or market!=r["five_market_ranks"] or [v["season_start"] for v in q]!=d["expected_seasons"]
        or [v["season_start"] for v in q if v["listed_qualified"]]!=r["listed_qualified_years"]):
        return None
    return r | {"scope":"documented_opponent_only","review_date":r["review_date"] if r in extra else registry["review_date"]}

def bound(d, league, team, season):
    p=d.get("ordinary_opponent_profile")
    return bool(p and (p["league_id"],p["team_id"],p["season"])==(league,team,season))
