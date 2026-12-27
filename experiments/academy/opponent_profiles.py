"""Reviewed ordinary-screen opponents, not a TOP classification or proof of disparity."""
import json

def load(root):
    p=root/"docs/ordinary-opponents-2026-12-27.json"
    return json.loads(p.read_text()) if p.exists() else {}

def verify(d, registry, cutoff):
    from .structural_dossiers_v3 import names
    if (registry.get("schema")!="academy-ordinary-opponents-v1"
        or registry.get("review_date")!="2026-12-27" or cutoff<"2026-12-27"
        or d["division"]!=1 or d["expected_seasons"]!=list(range(2021,2026))
        or d["user_approved_level"] is not None or not d["final_rank_market_review_ready"]):
        return None
    rows=[r for r in registry.get("clubs",[]) if r.get("country")==d["country"]
          and r.get("club") in names(d["country"],1,d["club"])]
    if len(rows)!=1: return None
    r=rows[0]; source=r.get("rank_source")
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
    return r | {"scope":"documented_opponent_only","review_date":registry["review_date"]}

def bound(d, league, team, season):
    p=d.get("ordinary_opponent_profile")
    return bool(p and (p["league_id"],p["team_id"],p["season"])==(league,team,season))
