"""Narrow delegated Saudi D1 review; AFC is not UEFA qualification evidence."""
import json
from urllib.parse import urlparse

ARCHIVE = "docs/saudi-afc-delegated-review-2026-12-29.json"
DATE = "2026-12-29"
REF = "delegated_saudi_unambiguous_review_2026-12-29"
YEARS = list(range(2021, 2026))
BINDINGS = {
    "Al Hilal": ("TOP1", "l_0Lpz1f", "t_2r8ytM"),
    "Al Nassr FC": ("TOP2", "l_0Lpz1f", "t_3sZ7Ha"),
}
ALIASES = {
    "Al Hilal": ["Al Hilal", "Al-Hilal", "Al-Hilal SFC"],
    "Al Nassr FC": ["Al Nassr FC", "Al Nassr", "Al-Nasr", "Al-Nassr FC"],
    "Al-Fayha": ["Al-Fayha", "Al-Fayha FC", "Faiha'a"],
    "Al Ittihad": ["Al Ittihad", "Al-Ittihad", "Al-Ittihad Club"],
    "Al Shabab": ["Al Shabab", "Al-Shabab", "Al-Shabab FC"],
    "Al-Taawoun": ["Al-Taawoun", "Al-Taawun", "Al-Taawoun FC"],
}
COMPETITIONS = {"AFC_CL", "AFC_CLE", "AFC_CL2"}
STAGES = {"winner", "final", "semi_final", "quarter_final", "round_of_16", "league_phase", "main_stage"}


def valid_url(value, hosts):
    try:
        p = urlparse(value)
        return p.scheme == "https" and p.hostname in hosts and not p.username and not p.password
    except (ValueError, TypeError, AttributeError):
        return False


def load(root):
    path = root / ARCHIVE
    return json.loads(path.read_text()) if path.is_file() else {}


def valid_archive(a):
    return (a.get("schema") == "academy-saudi-afc-delegated-review-v1"
            and a.get("review_date") == DATE and a.get("decision_reference") == REF
            and a.get("production_activation") is False)


def observations(a):
    if not valid_archive(a):
        return []
    output, seen = [], set()
    for row in a["campaigns"]:
        club, y, comp, status, url = (row[k] for k in ("club","edition_start","competition","status","source_url"))
        if (club not in ALIASES or type(y) is not int or y not in YEARS
                or row["edition"] != (str(y) if y < 2023 else f"{y}/{str(y+1)[-2:]}")
                or comp not in ({"AFC_CL"} if y < 2024 else {"AFC_CLE","AFC_CL2"})
                or status not in STAGES or (club,y) in seen
                or not valid_url(url, {"www.the-afc.com","assets.the-afc.com"})):
            raise ValueError("Invalid or duplicate Saudi AFC campaign observation")
        seen.add((club,y))
        output.append(dict(country="SA",aliases=ALIASES[club],season_start=y,edition=row["edition"],
                           competition=comp,status=status,source_url=url,review_date=DATE,archive=ARCHIVE))
    return output


def verify(d, a, cutoff):
    """Exact profiles only. Five D1 rosters prove continuous sporting membership;
    they do not prove administrative transition coverage or certify the league."""
    try:
        if (not valid_archive(a) or cutoff < DATE or d.get("country") != "SA"
                or d.get("division") != 1 or d.get("expected_seasons") != YEARS
                or d.get("final_rank_market_review_ready") is not True
                or d.get("continuous_d1_five_seasons") is not True
                or d.get("verified_d1_membership_years") != YEARS
                or d.get("comparable_season_market_years") != YEARS
                or d.get("division_transition_observations")
                or d.get("documented_other_division_years")
                or d.get("european_qualification_coverage")
                or d.get("user_approved_level") is not None
                or d.get("user_expert_validation") is not None
                or d.get("recorded_decision") is not None
                or d.get("automatic_opponent_decision_hold") is not False):
            return None
        from .structural_dossiers_v3 import names
        exact = names("SA",1,d["club"])
        rows = [r for r in a["clubs"] if r.get("club") in exact]
        if len(rows) != 1:
            return None
        r = rows[0]
        if ((r["level"],r["provider_league_id"],r["provider_team_id"]) != BINDINGS.get(r["club"])
                or (r["country"],r["division"],r["season"]) != ("SA",1,"2026/2027")
                or r["historical_exception"] is not False):
            return None
        finals = sorted([v for v in d["official_final_observations"] + d["secondary_final_observations"]
                         if v["season"] in YEARS],key=lambda v:v["season"])
        if ([v["season"] for v in finals] != YEARS
                or any(v["stage"] != "overall_final" or not 1 <= v["rank"] <= 18 for v in finals)
                or [[v["season"],v["rank"]] for v in finals] != r["five_year_ranks"]):
            return None
        market = sorted([v for v in d["season_market_comparisons"] if v["effective_date"] is None
                         and v["historical_roster_matches_archive"] is True],key=lambda v:v["season_start"])
        if ([v["season_start"] for v in market] != YEARS
                or [[v["season_start"],v["rank_min"],v["rank_max"],v["eur_m"]] for v in market] != r["market_comparisons"]):
            return None
        campaigns = sorted([[v["season_start"],v["competition"],v["status"],v["source_url"]]
                            for v in d["sporting_context_observations"] if v["competition"] in COMPETITIONS])
        imported = sorted([[v["season_start"],v["competition"],v["status"],v["source_url"]]
                           for v in observations(a) if v["aliases"] == ALIASES[r["club"]]])
        if campaigns != r["official_campaigns"] or campaigns != imported:
            return None
        title = r["title_evidence"]
        if ([title["season_start"],1] not in r["five_year_ranks"]
                or not valid_url(title["source_url"],{"www.spl.com.sa"})):
            return None
        # Narrow evidence requirements for these two named reviews, not a generic
        # TOP classifier. The second-tier Asian competition never counts as Elite.
        if r["level"] == "TOP1":
            if (sum(v["rank"] <= 2 for v in finals) < 4 or sum(v["rank"] == 1 for v in finals) < 2
                    or any(v["rank_min"] != 1 or v["rank_max"] != 1 for v in market)
                    or [v[0] for v in campaigns] != YEARS or any(v[1] == "AFC_CL2" for v in campaigns)):
                return None
        elif (any(v["rank"] > 3 for v in finals)
              or any(not 1 <= v["rank_min"] <= v["rank_max"] <= 4 for v in market)
              or sum(v["rank_max"] <= 2 for v in market) < 4
              or [v[0] for v in campaigns] != [2021,2023,2024,2025]
              or sum(v[1] in ("AFC_CL","AFC_CLE") for v in campaigns) != 3):
            return None
        return {**r,"archive":ARCHIVE,"scope":"club_structural_only","review_basis":REF,
                "review_date":DATE,"decision_authority":"delegated_review_not_explicit_user_approval",
                "continental_participation_years":[v[0] for v in campaigns],
                "verified_d1_membership_years":YEARS}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
