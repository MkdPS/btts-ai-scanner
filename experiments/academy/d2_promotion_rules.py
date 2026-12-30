"""Reviewed league-season promotion routes, not TOP equivalence or eligibility."""
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

ARCHIVE = "docs/d2-promotion-rules-2026-12-30.json"
REVIEWED = "2026-12-30"
HOSTS = {
    "EN": {"www.efl.com", "www.premierleague.com"},
    "FR": {"www.lfp.fr", "media.fff.fr", "www.fcsochaux.fr"},
    "ES": {"www.laliga.com", "rfef.es"},
    "DE": {"www.bundesliga.com"},
    "IT": {"www.figc.it", "www.seriec.com"},
}
MODES = {"none", "internal_playoff", "internal_then_d1", "direct_d1_playoff",
         "conditional_internal_playoff"}


def valid_source(url, country):
    try:
        p = urlparse(url)
        return p.scheme == "https" and p.hostname in HOSTS[country] and not p.username and not p.password
    except (TypeError, ValueError, KeyError, AttributeError):
        return False


def load(root, cutoff):
    """No backdating, no extrapolation, no silently accepted duplicates."""
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(REVIEWED):
            return {}
        p = Path(root) / ARCHIVE
        a = json.loads(p.read_text())
        if (a["schema"] != "academy-d2-promotion-rules-documentary-v1"
                or a["review_date"] != REVIEWED or a["production_activation"] is not False):
            return {}
        out = {}
        for r in a["rows"]:
            c,y = r["country"],r["season_start"]
            key = c,y
            mode, ranks = r["playoff_mode"],r["playoff_ranks"]
            if (c not in HOSTS or type(y) is not int or y not in range(2021,2027)
                    or type(r["division"]) is not int or r["division"] != 2 or key in out
                    or r["direct_ranks"] != [1,2] or mode not in MODES
                    or not isinstance(ranks,list) or any(type(n) is not int for n in ranks)
                    or ranks != list(range(3,3+len(ranks))) or len(ranks)>6
                    or (mode=="none") != (not ranks)
                    or (mode=="conditional_internal_playoff") != (r["third_fourth_gap_threshold"]==14)
                    or (mode in ("internal_then_d1","direct_d1_playoff")) != (r["d1_opponent_rank"] in (16,18))
                    or r["reserve_promotion_prohibited"] not in (True,None)
                    or not isinstance(r["source_urls"],list) or not r["source_urls"]
                    or not all(valid_source(u,c) for u in r["source_urls"])):
                return {}
            out[key] = {**r,"review_date":REVIEWED,"archive":ARCHIVE,
                        "individual_eligibility_verified":False}
        return out
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return {}


def nominal_zone(rule, rank):
    """Rank band only; do not infer actual advancement, licensing or equivalence."""
    if not rule or type(rank) is not int or rank < 1:
        return None
    if rank in rule["direct_ranks"]:
        return "nominal_direct_promotion_rank"
    if rank in rule["playoff_ranks"]:
        if rule["playoff_mode"] == "conditional_internal_playoff":
            return "conditional_promotion_rank_gap_unverified"
        return "nominal_playoff_rank"
    return "outside_nominal_promotion_ranks"
