"""Documentary-only final gap accounting, independent from match admission."""
from datetime import date
from urllib.parse import urlparse
from collections import Counter

REVIEWED = "2026-12-31"
DUBAI = "https://utdfc.ae/en/club"
DUBAI_PROMOTION = "https://www.reuters.com/sports/soccer/pirlo-appointed-manager-uae-second-tier-club-2025-07-25/"


def _valid_cutoff(cutoff):
    try:
        return date.fromisoformat(cutoff) >= date.fromisoformat(REVIEWED)
    except (ValueError, TypeError):
        return False


def evidence(country, division, name, years, cutoff, existing_path):
    if (country, division, name) != ("AE", 1, "Dubai United") or not _valid_cutoff(cutoff):
        return []
    if 2022 not in years or any(r["season_start"] == 2022 for r in existing_path):
        return []
    return [dict(season_start=2022, division=3, league="UAE Second Division",
                 historical_name="United FC", source_type="official_club_season_history",
                 source_url=DUBAI, identity_source_urls=[DUBAI_PROMOTION],
                 reviewed_date=REVIEWED, admission_use=False)]


def foundation_notes(country, division, name, years, cutoff):
    if (country, division, name) != ("AE", 1, "Dubai United") or not _valid_cutoff(cutoff) or 2021 not in years:
        return []
    return [dict(season_start=2021, reason="pre_2022_foundation_no_club_history",
                 source_url=DUBAI, reviewed_date=REVIEWED, admission_use=False)]


def _valid_note(note, cutoff):
    try:
        url = urlparse(note.get("source_url", ""))
        reviewed = date.fromisoformat(note.get("reviewed_date", ""))
        return (url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
                and reviewed <= date.fromisoformat(cutoff)
                and isinstance(note.get("reason"), str) and bool(note["reason"].strip())
                and note.get("admission_use") is False)
    except (ValueError, TypeError, AttributeError):
        return False


def disposition(expected, actual, notes, cutoff):
    """Explain gaps but never count a foundation/unknown-tier note as a season."""
    expected = set(expected)
    actual = expected & set(actual)
    missing = expected - actual
    noted = {n["season_start"] for n in notes if _valid_note(n, cutoff) and n.get("season_start") in missing}
    unknown = missing - noted
    status = ("unexplained_gaps" if unknown or len(expected) != 5 else
              "documented_gaps" if missing else "complete_five_seasons")
    return dict(status=status, expected_years=sorted(expected), actual_years=sorted(actual),
                missing_years=sorted(missing), explained_missing_years=sorted(noted),
                unexplained_missing_years=sorted(unknown), admission_use=False)


def unresolved_identity():
    return dict(status="identity_unresolved", reason="provider_identity_collision_or_missing_identity",
                admission_use=False)


def summarize(leagues):
    counts = Counter()
    exceptions = []
    for league in leagues:
        for club in league["clubs"]:
            audit = club.get("documentary_history_audit", {})
            status = audit.get("status", "not_evaluated")
            counts[status] += 1
            if status != "complete_five_seasons":
                exceptions.append(dict(country=league["country"], division=league["division"],
                    club=club.get("club"), team_id=club.get("team_id"), audit=audit))
    return dict(status_counts=dict(counts), exceptions=exceptions, admission_use=False)
