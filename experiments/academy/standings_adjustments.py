"""Reviewed administrative points, separate from sporting results.

Each decision is scoped to a provider league, team and season. An updated
decision replaces the previous entry (including zero for an annulment).
A pending appeal is never considered a final decision or official stake proof.
"""
from datetime import date, timedelta

DECISIONS = (
    {
        "league_id": "l_3FJFUl", "season": "2026/2027", "team_id": "t_2s2eyG",
        "team_name": "Marseille", "points_delta": -1, "effective_date": "2026-12-17",
        "reviewed_date": "2026-12-27", "status": "effective",
        "sources": [
            "https://www.lfp.fr/article/decision-de-la-commission-de-controle-des-clubs-professionnels-du-17-12-2026",
            "https://rmcsport.bfmtv.com/football/clubs/olympique-marseille/l-om-renonce-a-faire-appel-de-son-point-de-penalite-malgre-une-sanction-sportive-severe_AV-202612170916.html",
        ],
    },
    {
        "league_id": "l_2L6d1F", "season": "2026/2027", "team_id": "t_2J5yFC",
        "team_name": "Anderlecht", "points_delta": -1, "effective_date": "2026-12-01",
        "reviewed_date": "2026-12-27", "status": "appeal_pending",
        "sources": [
            "https://www.proleague.be/fr/jpl-classement",
            "https://bx1.be/categories/news/jupiler-pro-league-anderlecht-va-en-appel-de-la-perte-de-son-point-contre-le-club-bruges/",
        ],
    },
    {
        "league_id": "l_4DWyTT", "season": "2026/2027", "team_id": "t_4YyS8J",
        "team_name": "Southampton", "points_delta": -4, "effective_date": "2026-08-14",
        "reviewed_date": "2026-12-30", "status": "effective",
        "sources": [
            "https://www.efl.com/news/2026/may/19/efl-statement-southampton-football-club/",
            "https://www.efl.com/news/2026/may/21/efl-statement--written-reasons-relating-to-southampton-fc/",
            "https://www.efl.com/news/2026/june/25/the-2026-27-efl-fixtures-are-here/",
            "https://www.efl.com/news/2026/september/19/sky-bet-championship--post-match-stat-pack/",
        ],
    },
)


def adjustments(lid, season, teams, as_of, now, decisions=DECISIONS):
    """Return reviewed effective deltas or reject ambiguous/stale decisions."""
    result = {}
    seen = set()
    for d in decisions:
        if (d["league_id"], d["season"]) != (lid, season):
            continue
        team = d["team_id"]
        effective = date.fromisoformat(d["effective_date"])
        reviewed = date.fromisoformat(d["reviewed_date"])
        if effective > as_of.date():
            continue
        if (team in seen or teams.get(team, {}).get("team_name") != d["team_name"]
                or type(d["points_delta"]) is not int or effective > reviewed
                or reviewed > now.date() or not d["sources"]
                or d["status"] not in ("effective", "appeal_pending", "annulled")
                or (d["status"] == "annulled" and d["points_delta"] != 0)):
            raise ValueError("invalid_admin_adjustment")
        seen.add(team)
        # Recheck pending appeals weekly; do not silently perpetuate the penalty.
        if d["status"] == "appeal_pending" and now.date()-reviewed > timedelta(days=7):
            raise ValueError("administrative_appeal_review_expired")
        result[team] = dict(d)
    return result
