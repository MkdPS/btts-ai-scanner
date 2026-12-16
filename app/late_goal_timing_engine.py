"""Experimental live timing model for late-goal opportunities.

Scores are points out of 100, not probabilities. This model is deliberately
separate from the existing Late Goal scanner and only evaluates live matches.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass
class TeamStats:
    late_scored: float
    late_conceded: float
    home_away_scored: float
    home_away_conceded: float
    last5_form: float

    def validate(self):
        for name, value in vars(self).items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or not 0 <= value <= 100:
                raise ValueError(f"{name} must be a finite number between 0 and 100")


def timing_window_score(minute, stoppage_time_elapsed=None, stoppage_time_total=None):
    """Return timing points, remaining added time, and an exclusion reason."""
    if isinstance(minute, bool) or not isinstance(minute, int):
        raise ValueError("minute must be an integer")
    if minute < 75:
        return None, None, "before_late_goal_window"
    if minute > 100:
        return None, None, "outside_regular_time_window"
    if minute < 80:
        return 60.0, None, None
    if minute < 85:
        return 80.0, None, None
    if minute < 90:
        return 95.0, None, None
    if stoppage_time_total is None:
        return None, None, "official_added_time_unavailable"
    if isinstance(stoppage_time_total, bool) or not isinstance(stoppage_time_total, int) or not 0 <= stoppage_time_total <= 30:
        raise ValueError("stoppage_time_total must be an integer between 0 and 30")
    elapsed = stoppage_time_elapsed if stoppage_time_elapsed is not None else max(0, minute - 90)
    if isinstance(elapsed, bool) or not isinstance(elapsed, int) or not 0 <= elapsed <= 30:
        raise ValueError("stoppage_time_elapsed must be an integer between 0 and 30")
    remaining = stoppage_time_total - elapsed
    if remaining <= 0:
        return None, 0, "added_time_expired"
    if remaining >= 4:
        return 100.0, remaining, None
    if remaining >= 2:
        return 85.0, remaining, None
    return 65.0, remaining, None


def calculate_late_goal_timing_score(home, away, minute, stoppage_time_elapsed=None, stoppage_time_total=None):
    """Calculate an experimental timing score from historical recurrence + clock."""
    home.validate()
    away.validate()
    timing, remaining, reason = timing_window_score(minute, stoppage_time_elapsed, stoppage_time_total)
    if timing is None:
        return {"eligible": False, "reason": reason, "score": None, "selected": False,
                "threshold": 75, "timing": None, "stoppage_time_remaining": remaining}
    frequency = ((home.late_scored + away.late_scored) / 2) * 0.30
    conceded = ((home.late_conceded + away.late_conceded) / 2) * 0.25
    home_away = (home.home_away_scored + home.home_away_conceded + away.home_away_scored + away.home_away_conceded) / 4 * 0.20
    form = ((home.last5_form + away.last5_form) / 2) * 0.10
    timing_points = timing * 0.15
    score = round(frequency + conceded + home_away + form + timing_points, 2)
    return {"eligible": True, "reason": None, "score": score, "selected": score >= 75,
            "threshold": 75, "frequency": round(frequency, 2), "conceded": round(conceded, 2),
            "home_away": round(home_away, 2), "form": round(form, 2), "timing": round(timing_points, 2),
            "timing_window_score": timing, "stoppage_time_remaining": remaining}
