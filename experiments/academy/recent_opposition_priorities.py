"""Read-only targeted research queue: document only useful recent opponents."""
from .qualitative_context_v3 import history_window, recent_level
from app.prospective_audit import timestamp


def build(report, now):
    if report.get("status") != "fresh":
        return []
    from .context_v3 import research_deferred_outside_gap
    priorities = {}
    for row in report.get("rows", []):
        try:
            ctx = row["automatic_context"]
            if (row.get("structural_admission") is not True or
                ctx["disparity"]["decision"] is not True or row.get("history_refresh_required") is True
                or not timestamp(row["kickoff_datetime_utc"]) > now
                or research_deferred_outside_gap(row,now)):
                continue
            method = row["method"]
            if method == "team_goal":
                criterion, window, stat = "opponent_defensive_weakness", "venue_last_five", "goals_against"
            elif method == "ldem":
                criterion, window, stat = "outsider_offensive_behaviour", "last_five", "goals_for"
            else:
                continue
            proof = ctx["qualitative"][criterion]
            if criterion not in row["missing"] or proof.get("decision") is True:
                continue
            minimum = proof.get("minimum")
            matches = proof.get("qualifying_matches")
            if type(minimum) is not int or minimum < 1 or not isinstance(matches, list):
                continue
            side = "away" if row["side"] == "home" else "home"
            games = history_window(row, side, window, now)
            if games is None:
                continue
            ident = row["research_identity"]
            roster = set(row["context_roster_ids"])
            gap = minimum - len(set(matches))
            if gap <= 0:
                continue
            unknown = [g for g in games if g[stat] > 0 and g["opponent_id"] in roster
                       and g["match_id"] not in matches and recent_level(g, now, roster, ident) is None]
            # Do not research if even all unknown positive events could not
            # supply enough evidence. Unknown is never a qualifying result.
            if len(unknown) < gap:
                continue
            for g in unknown:
                key = (ident["league_id"], ident["season"], g["opponent_id"])
                item = priorities.setdefault(key, dict(league_id=key[0], season=key[1], team_id=key[2],
                    club=g.get("opponent_name"), first_kickoff=row["kickoff_datetime_utc"], cases=[]))
                case = dict(match_id=row["match_id"], method=method, criterion=criterion,
                    recent_match_id=g["match_id"], event_count=g[stat], additional_qualifying_matches_needed=gap)
                if case not in item["cases"]:
                    item["cases"].append(case)
                item["first_kickoff"] = min(item["first_kickoff"],row["kickoff_datetime_utc"])
        except (KeyError, TypeError, AttributeError, ValueError):
            continue
    return sorted(priorities.values(), key=lambda x:(x["first_kickoff"],-len(x["cases"]), x["team_id"]))
