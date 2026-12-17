"""Leakage-safe historical backtest using match-level archive and goal events.

Only matches strictly earlier than the target kickoff are used to build inputs.
Live Late Goal cannot be reconstructed without timestamped live snapshots and is
therefore deliberately excluded from this pre-match backtest.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.engine import btts_probability
from app.first_half_engine import FirstHalfTeamStats, calculate_first_half_score
from app.historical_stats import (
    btts_inputs, build_team_history, event_list_matches_score,
    first_half_inputs,
)
from app.recurrence_engine import _is_league_competition
from app.model_versions import MODEL_VERSIONS

ARCHIVE = Path("data/matches_archive.json")
EVENTS = Path("data/goal_events.json")
HISTORY = Path("data/history.json")
OUTPUT = Path(os.getenv("BACKTEST_OUTPUT", "backtest_report.json"))
THRESHOLD = 75.0
MAX_MATCHES = int(os.getenv("MAX_BACKTEST_MATCHES", "3000"))


def model_version_manifest() -> dict:
    """Identify exactly which formula versions are and are not backtested."""
    return {
        "backtested": {
            name: MODEL_VERSIONS[name]
            for name in ("BTTS", "First Half Goal")
        },
        "live_only_not_backtested": {
            name: MODEL_VERSIONS[name]
            for name in ("Late Goal", "Late Goal Timing")
        },
    }


def parse_date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except ValueError:
        return None


def matches_before_kickoff(prior_matches, kickoff):
    """Return only strictly earlier fixtures; simultaneous matches cannot leak."""
    eligible = []
    for row in prior_matches:
        previous_kickoff = parse_date(row.get("date"))
        if previous_kickoff is not None and previous_kickoff < kickoff:
            eligible.append(row)
    return eligible


def load_json(path, default):
    try:
        with path.open(encoding="utf-8") as file:
            value = json.load(file)
        return value if isinstance(value, type(default)) else default
    except (OSError, json.JSONDecodeError):
        return default


def goal_flags(events, score_home=None, score_away=None):
    if not isinstance(events, list):
        return None
    if score_home is not None and score_away is not None:
        if not event_list_matches_score(events, score_home, score_away):
            return None
    first_half = False
    late = False
    for event in events:
        if not isinstance(event, dict) or str(event.get("event_type") or event.get("type") or "").strip().lower() != "goal":
            continue
        try:
            raw_minute = str(event.get("minute")).strip()
            if "+" in raw_minute:
                base, added_text = raw_minute.split("+", 1)
                minute = int(base.strip())
                added = int(added_text.strip())
            else:
                minute = int(raw_minute)
                added = int(event.get("minute_added") or 0)
        except (TypeError, ValueError):
            continue
        if minute <= 45:
            first_half = True
        if minute >= 75:
            late = True
    return {"first_half": first_half, "late_goal": late}


def raw_components(pair, first_half):
    if first_half:
        scored_key, conceded_key = "first_half_scored", "first_half_conceded"
    else:
        scored_key, conceded_key = "late_scored", "late_conceded"
    home, away = pair
    return {
        "frequency": (home[scored_key] + away[scored_key]) / 2,
        "conceded": (home[conceded_key] + away[conceded_key]) / 2,
        "home_away": (
            home["home_away_scored"] + home["home_away_conceded"]
            + away["home_away_scored"] + away["home_away_conceded"]
        ) / 4,
        "form": (home["last5_form"] + away["last5_form"]) / 2,
        "dynamics": (home["attack_defense"] + away["attack_defense"]) / 2,
    }


def weighted_score(components, weights):
    return round(sum(components[key] * weights[key] for key in weights), 2)


def btts_calibration(rows):
    if not rows:
        return {"brier_score": None, "bins": []}
    brier = sum((row["score"] / 100 - float(bool(row["won"]))) ** 2 for row in rows) / len(rows)
    bins = []
    ranges = ((0, 50), (50, 60), (60, 70), (70, 75), (75, 80), (80, 90), (90, 101))
    for lower, upper in ranges:
        selected = [
            row for row in rows
            if lower <= row["score"] < upper
        ]
        if not selected:
            continue
        bins.append({
            "range": f"{lower}-{min(100, upper)}",
            "sample": len(selected),
            "mean_predicted_percent": round(sum(row["score"] for row in selected) / len(selected), 2),
            "observed_percent": round(100 * sum(bool(row["won"]) for row in selected) / len(selected), 2),
        })
    return {"brier_score": round(brier, 5), "bins": bins}


def is_domestic_league_match(match: dict, league_metadata: dict) -> bool:
    """Apply the same domestic-league-only scope as the live scanners."""
    league_id = match.get("league_id")
    metadata = league_metadata.get(str(league_id)) if league_id is not None else None
    return isinstance(metadata, dict) and _is_league_competition(metadata)


def event_sample_counts(matches, events_by_match, team_id):
    total = home = away = 0
    for match in matches:
        match_id = str(match.get("match_id"))
        if match_id not in events_by_match or not event_list_matches_score(
            events_by_match[match_id], match.get("score_home"), match.get("score_away")
        ):
            continue
        if str(match.get("home_team_id")) == str(team_id):
            total += 1
            home += 1
        elif str(match.get("away_team_id")) == str(team_id):
            total += 1
            away += 1
    return total, home, away


def empty_market():
    return {"evaluated": 0, "selected": 0, "won": 0, "lost": 0, "success_rate": None}


def strategy_availability():
    """State explicitly which strategies this pre-match archive can validate."""
    return {
        "Late Goal": {
            "status": "not_evaluable_without_live_snapshots",
            "prediction_type": "live_75_plus",
            "reason": (
                "Late Goal is a live-only strategy from minute 75. "
                "The historical archive has match events but no timestamped "
                "live prediction snapshots, so pre-match reconstruction would "
                "test a different strategy and is deliberately excluded."
            ),
        }
    }


def main():
    archive = load_json(ARCHIVE, {})
    events = load_json(EVENTS, {})
    history_cache = load_json(HISTORY, {})
    league_metadata = history_cache.get("leagues", {}) if isinstance(history_cache, dict) else {}
    if not archive:
        raise SystemExit("No match archive found. Run the daily historical sync first.")
    if not isinstance(league_metadata, dict) or not league_metadata:
        raise SystemExit("No league metadata found. Run the daily historical sync first.")

    matches = []
    for row in archive.values():
        if not isinstance(row, dict) or not is_domestic_league_match(row, league_metadata):
            continue
        kickoff = parse_date(row.get("date"))
        if not kickoff or not row.get("match_id") or not row.get("home_team_id") or not row.get("away_team_id"):
            continue
        if row.get("score_home") is None or row.get("score_away") is None:
            continue
        matches.append((kickoff, row))
    matches.sort(key=lambda pair: pair[0])

    groups = defaultdict(list)
    for kickoff, row in matches:
        groups[(str(row.get("league_id")), str(row.get("season")))].append((kickoff, row))
    if MAX_MATCHES > 0:
        groups = {
            key: rows[-MAX_MATCHES:]
            for key, rows in groups.items()
        }
    matches_in_window = sum(len(rows) for rows in groups.values())

    reports = {name: empty_market() for name in ("BTTS", "First Half Goal")}
    skipped = Counter()
    predictions = []
    evaluations = defaultdict(list)
    for group_matches in groups.values():
        prior = []
        for kickoff, target in group_matches:
            # Exclude same-kickoff timestamps too: no same-time result can leak
            # into another match's pre-match statistics.
            home_id = str(target["home_team_id"])
            away_id = str(target["away_team_id"])
            target_id = str(target["match_id"])
            home_name = (target.get("home_team") or {}).get("name") if isinstance(target.get("home_team"), dict) else None
            away_name = (target.get("away_team") or {}).get("name") if isinstance(target.get("away_team"), dict) else None

            # If the provider supplies only a date (no kickoff time), all
            # matches on that date are treated as simultaneous and excluded.
            eligible_prior = matches_before_kickoff(prior, kickoff)
            if len(eligible_prior) >= 8:
                history = build_team_history(eligible_prior, events)
                teams = history.get("teams", {})
                home_history = teams.get(home_id)
                away_history = teams.get(away_id)
                if home_history and away_history:
                    inputs = btts_inputs(home_history, away_history, history.get("league_average_goals_per_team_match"))
                    if inputs:
                        score = btts_probability(**inputs)
                        reports["BTTS"]["evaluated"] += 1
                        won = int(target["score_home"]) > 0 and int(target["score_away"]) > 0
                        evaluations["BTTS"].append({"score": score, "won": won})
                        if score >= THRESHOLD:
                            reports["BTTS"]["selected"] += 1
                            reports["BTTS"]["won" if won else "lost"] += 1
                            predictions.append({
                                "match_id": target_id, "league": target.get("league_name"),
                                "home_team": home_name, "away_team": away_name,
                                "scanner": "BTTS", "score": score, "outcome": "won" if won else "lost",
                                "kickoff": target.get("date"),
                            })
                    else:
                        skipped["BTTS_insufficient_team_or_venue_sample"] += 1

                    target_events = events.get(target_id)
                    flags = goal_flags(
                        target_events, target.get("score_home"), target.get("score_away")
                    )
                    if flags is None:
                        skipped["event_history_missing_or_inconsistent_for_target"] += 1
                    else:
                        scanner = "First Half Goal"
                        h_total, h_home, _ = event_sample_counts(eligible_prior, events, home_id)
                        a_total, _, a_away = event_sample_counts(eligible_prior, events, away_id)
                        if h_total < 8 or a_total < 8 or h_home < 5 or a_away < 5:
                            skipped[scanner + "_insufficient_event_sample"] += 1
                        else:
                            pair = first_half_inputs(home_history, away_history)
                            if not pair:
                                skipped[scanner + "_missing_rates"] += 1
                            else:
                                result = calculate_first_half_score(
                                    FirstHalfTeamStats(**pair[0]), FirstHalfTeamStats(**pair[1])
                                )
                                won = flags["first_half"]
                                reports[scanner]["evaluated"] += 1
                                evaluations[scanner].append({
                                    "score": result["score"], "won": won,
                                    "components": raw_components(pair, True),
                                })
                                if result["score"] >= THRESHOLD:
                                    reports[scanner]["selected"] += 1
                                    reports[scanner]["won" if won else "lost"] += 1
                                    predictions.append({
                                        "match_id": target_id, "league": target.get("league_name"),
                                        "home_team": home_name, "away_team": away_name,
                                        "scanner": scanner, "score": result["score"],
                                        "outcome": "won" if won else "lost", "kickoff": target.get("date"),
                                    })
                else:
                    skipped["team_history_missing"] += 1
            else:
                skipped["fewer_than_8_prior_matches_in_league"] += 1
            prior.append(target)

    threshold_analysis = {}
    for scanner, rows in evaluations.items():
        threshold_analysis[scanner] = {}
        for candidate_threshold in (75, 80, 85, 90):
            selected_rows = [row for row in rows if row["score"] >= candidate_threshold]
            won = sum(bool(row["won"]) for row in selected_rows)
            lost = len(selected_rows) - won
            decided = won + lost
            threshold_analysis[scanner][str(candidate_threshold)] = {
                "selected": decided,
                "won": won,
                "lost": lost,
                "success_rate": round(100 * won / decided, 2) if decided else None,
                "minimum_sample_met": decided >= 30,
            }

    weight_profiles = {
        "baseline_30_25_20_15_10": {
            "frequency": 0.30, "conceded": 0.25, "home_away": 0.20,
            "form": 0.15, "dynamics": 0.10,
        },
        "frequency_35_25_20_10_10": {
            "frequency": 0.35, "conceded": 0.25, "home_away": 0.20,
            "form": 0.10, "dynamics": 0.10,
        },
        "conceded_30_30_20_10_10": {
            "frequency": 0.30, "conceded": 0.30, "home_away": 0.20,
            "form": 0.10, "dynamics": 0.10,
        },
        "form_25_25_20_20_10": {
            "frequency": 0.25, "conceded": 0.25, "home_away": 0.20,
            "form": 0.20, "dynamics": 0.10,
        },
        "venue_25_25_25_15_10": {
            "frequency": 0.25, "conceded": 0.25, "home_away": 0.25,
            "form": 0.15, "dynamics": 0.10,
        },
    }
    weight_sensitivity = {}
    for scanner in ("First Half Goal",):
        weight_sensitivity[scanner] = {}
        for profile_name, weights in weight_profiles.items():
            selected_rows = [
                row for row in evaluations.get(scanner, [])
                if weighted_score(row["components"], weights) >= THRESHOLD
            ]
            won = sum(bool(row["won"]) for row in selected_rows)
            decided = len(selected_rows)
            weight_sensitivity[scanner][profile_name] = {
                "selected": decided,
                "won": won,
                "lost": decided - won,
                "success_rate": round(100 * won / decided, 2) if decided else None,
                "minimum_sample_met": decided >= 30,
                "weights_percent": {key: int(value * 100) for key, value in weights.items()},
            }

    for summary in reports.values():
        decided = summary["won"] + summary["lost"]
        summary["success_rate"] = round(100 * summary["won"] / decided, 2) if decided else None
        summary["roi_percent"] = None
        summary["roi_status"] = "not_available_historical_odds_missing"

    output = {
        "status": "ok",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "PitchAPI match archive + goal events",
        "method": "Strict chronological walk-forward; only matches before kickoff are used.",
        "threshold": THRESHOLD,
        "model_versions": model_version_manifest(),
        "max_matches": MAX_MATCHES,
        "matches_in_archive_window": matches_in_window,
        "max_matches_per_league": MAX_MATCHES,
        "leagues_tested": len(groups),
        "markets": reports,
        "strategy_availability": strategy_availability(),
        "btts_calibration": btts_calibration(evaluations.get("BTTS", [])),
        "threshold_analysis": threshold_analysis,
        "weight_sensitivity": weight_sensitivity,
        "skipped_reasons": dict(skipped),
        "predictions": predictions,
        "limitations": [
            "This is a historical reconstruction, not a guarantee of future performance.",
            "Late Goal is live-only from minute 75 and is not backtested without timestamped live prediction snapshots; no pre-match proxy is substituted.",
            "ROI is unavailable because historical market odds are not present in the archive.",
            "Only markets with a score of at least 75 are counted as selections.",
        ],
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in output.items() if key != "predictions"}, ensure_ascii=False, indent=2))
    print(f"Backtest report written to {OUTPUT}")


if __name__ == "__main__":
    main()
