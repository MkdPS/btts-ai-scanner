"""Reuse reviewed lower-tier membership in D2 dossiers, without inventing ranks.

Documentary rows retain their original source and review date. Only positive
final-table evidence may fill a missing year for the mixed D1/D2 disparity
proof; the research view also shows other documented membership evidence.
"""
from datetime import date
from urllib.parse import urlparse
from . import (england_lower_tier_membership, france_lower_tier_membership,
               spain_lower_tier_membership, germany_lower_tier_membership,
               italy_lower_tier_membership)

REGISTRIES = {
    "EN": england_lower_tier_membership, "FR": france_lower_tier_membership,
    "ES": spain_lower_tier_membership, "DE": germany_lower_tier_membership,
    "IT": italy_lower_tier_membership,
}
FINAL_TABLES = {"official_final_table", "secondary_final_table"}


def _source_ok(value):
    try:
        u=urlparse(value)
        return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password
    except (ValueError,TypeError,AttributeError):
        return False


def lower_tier(country, club, years, cutoff, base):
    """Reuse exact current club names, never fuzzy matching or assumed absence."""
    registry=REGISTRIES.get(country)
    if registry is None:
        return []
    try:
        expected=set(years)
        known=[r["season_start"] for r in base]
        if (len(expected)!=5 or len(known)!=len(set(known)) or not set(known)<=expected
                or any(r["division"] not in (1,2) for r in base)):
            return []
        rows=registry.evidence(country,2,club,years,cutoff,base)
        if (len({r["season_start"] for r in rows})!=len(rows) or any(
                r["season_start"] not in expected-set(known)
                or type(r["division"]) is not int or r["division"] not in (3,4,5)
                or r["admission_use"] is not False or not _source_ok(r["source_url"])
                or date.fromisoformat(r["reviewed_date"])>date.fromisoformat(cutoff)
                for r in rows)):
            return []
        return rows
    except (KeyError,TypeError,ValueError,AttributeError):
        return []


def review(country, club, years, cutoff, base, missing_market):
    rows=lower_tier(country,club,years,cutoff,base)
    known=sorted({r["season_start"] for r in base+rows})
    outside={r["season_start"] for r in base+rows if r["division"]!=2}
    return dict(admission_use=False, known_division_years=known,
                missing_division_years=sorted(set(years)-set(known)),
                documentary_lower_tier_membership=rows,
                missing_d2_market_explained_by_other_division=sorted(set(missing_market)&outside),
                missing_d2_market_unexplained=sorted(set(missing_market)-outside),
                d1_membership_years=sorted(r["season_start"] for r in base if r["division"]==1),
                same_d2_membership_years=sorted(r["season_start"] for r in base if r["division"]==2))


def final_table_path(country, club, years, cutoff, base):
    """Build the mixed-proof path from original table evidence only.

    The registry is read directly again, not from caller-supplied diagnostic
    fields. Other source types remain documentary and cannot certify a match.
    """
    extra=[dict(season_start=r["season_start"],division=r["division"],club=club,
                evidence={**r,"basis":"reviewed_lower_tier_final_table"})
           for r in lower_tier(country,club,years,cutoff,base)
           if r["source_type"] in FINAL_TABLES]
    return sorted(base+extra,key=lambda r:r["season_start"])
