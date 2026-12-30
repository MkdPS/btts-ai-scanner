"""User-approved D2 HORS TOP rule; exact identity and historical exception gate.

This is a club profile, not a TOP certificate or admission to either method.
Five D2 final ranks and five comparable relative valuations are derived afresh.
"""
import json
from urllib.parse import urlparse
from . import d2_promotion_rules as promotion

ARCHIVE = "docs/d2-hors-top-history-2026-12-30.json"
DATE = "2026-12-30"
REF = "user_approved_automatic_d2_hors_top_2026-12-30"
YEARS = list(range(2021, 2026))
OLDER = list(range(2016, 2021))
HISTORICAL_PLAYOFF_END = {"EN": 6, "FR": 5, "DE": 3, "ES": 6}
HISTORY_HOSTS = {"www.rsssf.org", "rsssf.org", "media.fff.fr",
                 "www.fc-erzgebirge.de", "www.ksc.de", "www.transfermarkt.fr",
                 "www.burgoscf.es", "www.laliga.com"}


def source_ok(url):
    try:
        p = urlparse(url)
        return p.scheme == "https" and p.hostname in HISTORY_HOSTS and not p.username and not p.password
    except (AttributeError, TypeError, ValueError):
        return False


def load(root):
    p = root / ARCHIVE
    try:
        archive = json.loads(p.read_text())
    except (OSError, ValueError):
        archive = {}
    return {"archive": archive, "promotion_rules": promotion.load(root, DATE)}


def verify(d, registry, cutoff):
    """Only apply to reviewed ten-season identity bindings, never infer an exception away."""
    try:
        from .structural_dossiers_v3 import names, valid_date
        a, rules = registry["archive"], registry["promotion_rules"]
        if (not valid_date(cutoff) or cutoff < DATE or a["schema"]!="academy-d2-hors-top-history-v1"
                or a["review_date"]!=DATE or a["decision_reference"]!=REF or a["production_activation"] is not False
                or d["division"]!=2 or d["expected_seasons"]!=YEARS
                or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"]!=YEARS or d["documented_other_division_years"]
                or d["division_transition_observations"] or d["recorded_decision"] is not None
                or d["user_approved_level"] is not None or d["user_expert_validation"] is not None
                or d["automatic_opponent_decision_hold"] is not False or d["certified"]
                or d["sporting_context_observations"] or d["european_qualification_coverage"]):
            return None
        country = d["country"]
        rows = [r for r in a["clubs"] if r["country"]==country and r["division"]==2
                and r["club"] in names(country,2,d["club"])]
        if len(rows)!=1:
            return None
        r = rows[0]
        identity=(r["league_id"],r["team_id"],r["season"])
        if (r["season"]!="2026/2027" or not all(isinstance(v,str) and v for v in identity)
                or sum((x["league_id"],x["team_id"],x["season"])==identity for x in a["clubs"])!=1
                or r["historical_exception"] is not False):
            return None
        old=r["older_history"]
        if ([x["season_start"] for x in old]!=OLDER or any(
                type(x["division"]) is not int or x["division"] not in (2,3,4)
                or type(x["rank"]) is not int or x["rank"]<1 or not source_ok(x["source_url"])
                or (x["division"]==2 and (x["stage"]!="overall_final" or x["rank"]<=HISTORICAL_PLAYOFF_END[country]))
                for x in old) or not all(source_ok(u) for u in r["context_sources"])):
            return None
        path=d["historical_division_path"]
        if ([x["season_start"] for x in path]!=YEARS or any(x["division"]!=2 for x in path)):
            return None
        finals=sorted([x for x in d["official_final_observations"]+d["secondary_final_observations"]
                        if x["season"] in YEARS],key=lambda x:x["season"])
        market=sorted([x for x in d["season_market_comparisons"] if x["effective_date"] is None
                       and x["historical_roster_matches_archive"] is True],key=lambda x:x["season_start"])
        if ([x["season"] for x in finals]!=YEARS or [x["season_start"] for x in market]!=YEARS
                or any(x["stage"]!="overall_final" or type(x["rank"]) is not int or x["rank"]<1 for x in finals)
                or any(type(x["rank_min"]) is not int or type(x["rank_max"]) is not int
                       or not 4<x["rank_min"]<=x["rank_max"]<=x["comparison_clubs"] for x in market)):
            return None
        for f,m in zip(finals,market):
            rule=rules.get((country,f["season"]))
            if (not rule or rule["review_date"]!=DATE or f["rank"]>m["comparison_clubs"]
                    or promotion.nominal_zone(rule,f["rank"])!="outside_nominal_promotion_ranks"):
                return None
        # The Spanish 2025 rank-7 boundary is corroborated by the actual
        # playoff participants, not inferred from a hypothetical reserve vacancy.
        if country=="ES" and (r["club"]!="Burgos CF" or
                "https://www.laliga.com/noticias/quienes-juegan-el-play-off-de-ascenso" not in r["context_sources"]):
            return None
        return {**r,"classification":"HORS_TOP","scope":"documented_opponent_only",
                "profile_basis":REF,"review_date":DATE,"archive":ARCHIVE,
                "decision_authority":"user_approved_automatic_rule",
                "five_final_ranks":[x["rank"] for x in finals],
                "five_market_ranks":[[x["rank_min"],x["rank_max"]] for x in market],
                "weak_opponent_automatically":False,"match_admission":False}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
