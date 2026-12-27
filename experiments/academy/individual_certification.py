"""Reviewed club-level certifications, separate from match/production admission."""
import json

ARCHIVE = "docs/individual-club-certifications-2026-12-27.json"
SCHEMA = "academy-individual-certification-v1"
BASEL_ABSENCE = "https://report.sfl.ch/report/sportlicher-rueckblick/2024-25/grosse-namen-bern-die-lange-reise-des-fc-lugano"


def load(root):
    p = root / ARCHIVE
    return json.loads(p.read_text()) if p.exists() else {}


def verify(d, registry, cutoff):
    """Only explicit reviewed snapshots, never derive a level from ranks alone."""
    if registry.get("schema") != SCHEMA or d["division"] != 1:
        return None
    decision = d.get("recorded_decision")
    if not d.get("user_approved_level") or not decision:
        return None
    matches = [r for r in registry.get("clubs", []) if
               (r.get("country"), r.get("division"), r.get("club")) ==
               (d["country"], d["division"], decision["club"])]
    if len(matches) != 1:
        return None
    r = matches[0]
    from .structural_dossiers_v3 import valid_date
    reviewed = r.get("review_date")
    years = d["expected_seasons"]
    if (not valid_date(reviewed) or reviewed > cutoff or r.get("seasons") != years
            or r.get("level") != d["user_approved_level"] or not d["final_rank_market_review_ready"]
            or not d["official_final_recurrence"] or not d["ten_year_official_final_recurrence"]):
        return None
    actual = [[v["season"], v["rank"]] for v in d["official_final_observations"]]
    if actual != r.get("ten_year_ranks"):
        return None
    market = [[v["season_start"], v["rank_min"], v["rank_max"], v["eur_m"]]
              for v in d["season_market_comparisons"] if v["historical_roster_matches_archive"]
              and v["effective_date"] is None]
    if sorted(market) != r.get("market_comparisons") or len(market) != 5:
        return None
    if d["division_transition_coverage_years"] != years[1:] or d["division_transition_observations"]:
        return None
    europe = {v["season_start"] for v in d["sporting_context_observations"]
              if v["competition"] in ("UCL", "UEL", "UECL") and v["status"] != "not_main_stage"}
    absence = r.get("documented_nonparticipation", [])
    if absence:
        if (d["country"], decision["club"]) != ("CH", "Basel") or absence != [
                {"season_start": 2024, "source_url": BASEL_ABSENCE}]:
            return None
    if europe & {v["season_start"] for v in absence}:
        return None
    if europe != set(r.get("europe_participation_years", [])) or (
            europe | {v["season_start"] for v in absence}) != set(years):
        return None
    return {**r, "archive": ARCHIVE, "scope": "club_structural_only"}


def bound(d, league_id, team_id):
    cert = d.get("individual_certification")
    return bool(d.get("certified") and cert and
                (cert.get("provider_league_id"), cert.get("provider_team_id")) == (league_id, team_id))
