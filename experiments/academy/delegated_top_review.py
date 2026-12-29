"""Narrow delegated review of complete, unambiguous Austrian profiles.

No implicit user approval, no historical exception, no league/match activation.
Evidence is revalidated against independent archives on every report.
"""
import json

ARCHIVE = "docs/delegated-austria-top-review-2026-12-29.json"
REF = "delegated_unambiguous_club_review_2026-12-29"
DATE = "2026-12-29"
YEARS = list(range(2021, 2026))
BINDINGS = {
    "Salzburg": ("TOP1", "l_3zsMpo", "t_2Mf10x"),
    "Sturm Graz": ("TOP2", "l_3zsMpo", "t_0qB4tc"),
}


def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.exists() else {}


def verify(d, archive, cutoff):
    if (archive.get("schema") != "academy-delegated-top-review-v1"
            or archive.get("review_date") != DATE or cutoff < DATE
            or archive.get("decision_reference") != REF
            or archive.get("production_activation") is not False
            or d.get("country") != "AT" or d.get("division") != 1
            or d.get("expected_seasons") != YEARS
            or not d.get("final_rank_market_review_ready")
            or not d.get("continuous_d1_five_seasons")
            or d.get("user_approved_level") is not None
            or d.get("user_expert_validation") is not None):
        return None
    from .structural_dossiers_v3 import names
    exact = names("AT",1,d["club"])
    rows = [r for r in archive.get("clubs",[]) if r.get("club") in exact]
    if len(rows) != 1:
        return None
    r = rows[0]
    identity = (r.get("level"),r.get("provider_league_id"),r.get("provider_team_id"))
    if (identity != BINDINGS.get(r.get("club"))
            or r.get("country") != "AT" or r.get("division") != 1
            or r.get("season") != "2026/2027" or r.get("historical_exception") is not False):
        return None
    decision = d.get("recorded_decision")
    # Existing Salzburg TOP1 is a historical candidate, not an approved level.
    # Any other/conflicting/duplicate decision remains a hold.
    if decision is not None:
        if (r["club"] != "Salzburg" or decision.get("club") != "Salzburg"
                or decision.get("status") != "candidate_historical" or decision.get("top") != 1):
            return None
    elif d.get("automatic_opponent_decision_hold") is not False:
        return None
    finals = sorted([v for v in d["official_final_observations"] + d["secondary_final_observations"]
                     if v["season"] in YEARS],key=lambda v:v["season"])
    if ([v["season"] for v in finals] != YEARS
            or any(v["stage"] != "overall_final" or not 1 <= v["rank"] <= 12 for v in finals)
            or [[v["season"],v["rank"]] for v in finals] != r.get("five_year_ranks")
            or sum(v["rank"] <= 2 for v in finals) < 4
            or sum(v["rank"] == 1 for v in finals) < 2):
        return None
    market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                     and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
    if ([v["season_start"] for v in market] != YEARS
            or any(not 1 <= v["rank_min"] <= v["rank_max"] <= (1 if r["level"] == "TOP1" else 4) for v in market)
            or [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market] != r.get("market_comparisons")):
        return None
    path = d.get("historical_division_path",[])
    if ([v["season_start"] for v in path] != YEARS or any(v["division"] != 1 for v in path)
            or d.get("division_transition_coverage_years") != YEARS[1:] or d.get("division_transition_observations")):
        return None
    q = d["european_qualification_coverage"]
    if ([v["season_start"] for v in q] != YEARS or any(v["listed_qualified"] is not True for v in q)
            or [v["entry_stage"] for v in q] != r.get("initial_competition_entries")):
        return None
    campaigns = sorted([[v["season_start"],v["competition"],v["status"],v["source_url"]]
                         for v in d["sporting_context_observations"] if v["competition"] in ("UCL","UEL","UECL")])
    if (campaigns != r.get("official_campaigns") or [v[0] for v in campaigns] != YEARS
            or any(v[2] not in ("round_of_16","group","league_phase") for v in campaigns)
            or (r["level"] == "TOP1" and sum(v[1] == "UCL" for v in campaigns) < 4)):
        return None
    return {**r,"archive":ARCHIVE,"scope":"club_structural_only","review_basis":REF,
            "review_date":DATE,"decision_authority":"delegated_review_not_explicit_user_approval"}
