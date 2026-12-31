"""Shared documentary-only membership review for explicitly mapped aliases."""
from datetime import date
from . import division_transition_evidence as transitions


def review(history, country, division, name, years, cutoff, existing_path,
           *, target_country, aliases_by_name, identity_by_name, lower_records, reviewed, lower_league):
    """Return (reused archive memberships, new sourced lower-tier memberships).

    Only a unique positive entry in validated, disjoint D1/D2 tables is
    reused. A lower-tier year requires explicit positive source evidence, never
    simply absence from higher divisions. Ambiguous aliases fail closed.
    """
    if (country, division) != (target_country, 1) or name not in aliases_by_name:
        return [], []
    try:
        if date.fromisoformat(cutoff) < date.fromisoformat(reviewed):
            return [], []
    except (TypeError, ValueError):
        return [], []
    known = {row["season_start"] for row in existing_path}
    aliases = aliases_by_name[name] | {name}
    reused, lower = [], []
    for year in sorted(set(years) & transitions.EXPECTED[target_country].keys()):
        a, b = (transitions._table(history, country, tier, year, cutoff) for tier in (1, 2))
        if not a or not b or a[0] & b[0]:
            continue
        hits = (a[0] | b[0]) & aliases
        if len(hits) > 1:
            return [], []
        if year in known:
            continue
        identity = identity_by_name.get(name, [])
        if hits:
            path = transitions.membership_path(history, country, aliases, [year], cutoff)
            if len(path) != 1:
                return [], []
            reused.append(dict(path[0], admission_use=False, documentary_alias_review_date=reviewed,
                               identity_source_urls=list(identity)))
        elif (name, year) in lower_records:
            historical, url, *kind = lower_records[(name, year)]
            lower.append(dict(season_start=year, division=3, league=lower_league,
                              historical_name=historical, source_url=url,
                              source_type=kind[0] if kind else "official_federation_season_report",
                              reviewed_date=reviewed, identity_source_urls=list(identity),
                              admission_use=False))
    return reused, lower
