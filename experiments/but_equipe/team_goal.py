"""Experimental, independent, home-team goal screening and walk-forward audit.

Not a calibrated probability. No production calls, odds or wagering actions.
Prior history is league/season-local and strictly before the fixture date.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import groupby

# Explicit pilot subset of domestic divisions in the existing archive.
PILOT_LEAGUES = frozenset({
    "l_3hvsne", "l_47077Y", "l_1Isor4", "l_4DWyTT", "l_0ErfuF",
    "l_3kyHLd", "l_0ahLw8", "l_1W6idJ", "l_3FJFUl", "l_0275VP",
    "l_4WFCIZ", "l_0ALvwF", "l_0jy5yE",
})
THRESHOLD = 75.0
MIN_TOTAL = 8
MIN_VENUE = 5
MIN_LEAGUE = 30
PRIOR_MATCHES = 3
GAP_PPG = 0.5
HOLDOUT_START = "2026-11-01"


@dataclass(frozen=True)
class Match:
    id: str
    day: str
    league: str
    season: str
    home: str
    away: str
    hg: int
    ag: int

    @classmethod
    def from_record(cls, r: dict) -> Match:
        if r.get("status") != "finished":
            raise ValueError("non-final match")
        fields = [r.get(k) for k in ("id", "date", "league_id", "season", "home_team_id", "away_team_id")]
        if any(not isinstance(v, str) or not v.strip() for v in fields):
            raise ValueError("missing identity/date")
        match_id, day, league, season, home, away = fields
        if date.fromisoformat(day).isoformat() != day or home == away:
            raise ValueError("invalid date or teams")
        def goals(k):
            v = r.get(k)
            if type(v) is int and v >= 0:
                return v
            if type(v) is str and v.isascii() and v.isdigit():
                return int(v)
            raise ValueError("missing/invalid goals")
        return cls(match_id, day, league, season, home, away, goals("score_home"), goals("score_away"))


@dataclass(frozen=True)
class TeamGame:
    day: str
    home: bool
    gf: int
    ga: int

    @property
    def points(self) -> int:
        return 3 if self.gf > self.ga else 1 if self.gf == self.ga else 0


def score_fixture(home: list[TeamGame], away: list[TeamGame],
                  league_results: list[Match], fixture_day: str) -> dict:
    """Inputs must contain a complete observed prior league archive, not future data."""
    if any(x.day >= fixture_day for x in (*home, *away, *league_results)):
        raise ValueError("future or same-day information")
    home = sorted(home, key=lambda x: x.day)
    away = sorted(away, key=lambda x: x.day)
    hs = [g for g in home if g.home][-10:]
    av = [g for g in away if not g.home][-10:]
    samples = {"home_total": len(home), "away_total": len(away),
               "home_at_home": len(hs), "away_on_road": len(av),
               "league_prior": len(league_results)}
    if (len(home) < MIN_TOTAL or len(away) < MIN_TOTAL or len(hs) < MIN_VENUE
            or len(av) < MIN_VENUE or len(league_results) < MIN_LEAGUE):
        return {"status": "insufficient_history", "samples": samples,
                "score": None, "context_available": False}
    prior = sum(g.hg > 0 for g in league_results) / len(league_results)
    def smoothed(games, pred):
        return (sum(pred(g) for g in games) + PRIOR_MATCHES * prior) / (len(games) + PRIOR_MATCHES)
    # The four components measure occurrence, not goal totals alone.
    components = {
        "home_scoring_at_home": smoothed(hs, lambda g: g.gf > 0),
        "away_conceding_away": smoothed(av, lambda g: g.ga > 0),
        "home_recent_scoring": sum(g.gf > 0 for g in home[-5:]) / 5,
        "away_recent_conceding": sum(g.ga > 0 for g in away[-5:]) / 5,
    }
    weights = (0.40, 0.35, 0.15, 0.10)
    score = 100 * sum(w * v for w, v in zip(weights, components.values()))
    # Unvalidated single-season proxy; not structural strength or genuine urgency.
    ppg_gap = sum(g.points for g in home) / len(home) - sum(g.points for g in away) / len(away)
    counterperformance = not home[-1].home and home[-1].points < 3
    return {"status": "scored", "samples": samples, "score": score,
            "components": components, "league_home_goal_baseline": prior,
            "recent_ppg_gap": ppg_gap, "away_counterperformance": counterperformance,
            "passes_score": score >= THRESHOLD,
            "passes_proxy": score >= THRESHOLD and counterperformance and ppg_gap >= GAP_PPG,
            "context_available": False, "full_context_selection": None}


def wilson(w, n):
    if not n:
        return None
    p, z = w / n, 1.959963984540054
    d = 1 + z*z/n
    c = (p+z*z/(2*n))/d
    h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(100*(c-h), 2), round(100*(c+h), 2)]


def audit(rows, start=HOLDOUT_START):
    groups = defaultdict(list)
    rejected = defaultdict(int)
    seen = set()
    for r in rows:
        try:
            m = Match.from_record(r)
        except (ValueError, TypeError):
            rejected["invalid"] += 1
            continue
        if m.league not in PILOT_LEAGUES:
            rejected["outside_pilot"] += 1
            continue
        if m.id in seen:
            rejected["duplicate"] += 1
            continue
        seen.add(m.id)
        groups[(m.league, m.season)].append(m)

    metrics = defaultdict(lambda: {"n": 0, "won": 0})
    counts = defaultdict(int)
    by_league = defaultdict(lambda: defaultdict(lambda: {"n":0,"won":0}))
    evaluated_dates = []
    def add(k, won, league):
        for d in (metrics[k], by_league[league][k]):
            d["n"] += 1
            d["won"] += int(won)

    for (league, season), matches in groups.items():
        previous = []
        histories = defaultdict(list)
        for day, day_matches in groupby(sorted(matches, key=lambda m: (m.day, m.id)), key=lambda m: m.day):
            games = list(day_matches)
            # If a team occurs twice on a date, chronology cannot be determined.
            appearances = defaultdict(int)
            for m in games:
                appearances[m.home] += 1
                appearances[m.away] += 1
            conflict = any(v > 1 for v in appearances.values())
            if conflict:
                counts["ambiguous_day_matches"] += len(games)
                # Subsequent history could be incomplete: quarantine this league-season.
                counts["quarantined_league_seasons"] += 1
                break
            for m in games:
                if day < start:
                    continue
                counts["holdout_matches"] += 1
                evaluated_dates.append(day)
                won = m.hg > 0
                add("all_home_teams", won, league)
                pred = score_fixture(histories[m.home], histories[m.away], previous, day)
                if pred["status"] != "scored":
                    counts["insufficient"] += 1
                    continue
                add("eligible_home_teams", won, league)
                if pred["passes_score"]:
                    add("statistical_core_75", won, league)
                if pred["passes_proxy"]:
                    add("statistical_core_with_proxy", won, league)
            # Only AFTER scoring every fixture that day.
            for m in games:
                histories[m.home].append(TeamGame(day, True, m.hg, m.ag))
                histories[m.away].append(TeamGame(day, False, m.ag, m.hg))
                previous.append(m)

    def complete(d):
        n = d["n"]
        return {**d, "lost": n-d["won"], "rate_pct": round(100*d["won"]/n,2) if n else None,
                "wilson_95_nominal_pct": wilson(d["won"], n)}
    labels = ("all_home_teams","eligible_home_teams","statistical_core_75","statistical_core_with_proxy")
    return {"version": "home_team_goal_experiment_v1", "threshold": THRESHOLD,
            "score_is_probability": False, "start": start,
            "end": max(evaluated_dates) if evaluated_dates else None,
            "archive_pilot_matches": sum(len(ms) for ms in groups.values()), "league_seasons": len(groups),
            "rejected": dict(rejected), "counts": dict(counts),
            "metrics": {k: complete(metrics[k]) for k in labels},
            "by_league": {k: {label:complete(v[label]) for label in labels} for k,v in by_league.items()},
            "genuine_context": "not_evaluable",
            "roi": None, "roi_reason": "no authentic entry odds for this market"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", help="Existing matches_archive.json or pilot TSV")
    p.add_argument("--start", default=HOLDOUT_START)
    args = p.parse_args()
    with open(args.archive, encoding="utf-8") as f:
        if args.archive.endswith(".tsv"):
            rows = list(csv.DictReader(f, delimiter="\t"))
        else:
            data = json.load(f)
            rows = list(data.values()) if isinstance(data, dict) else data
    print(json.dumps(audit(rows, args.start), indent=2, ensure_ascii=False))
