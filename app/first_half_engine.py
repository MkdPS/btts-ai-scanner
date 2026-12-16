from dataclasses import dataclass
from math import isfinite


@dataclass
class FirstHalfTeamStats:
    first_half_scored: float
    first_half_conceded: float
    home_away_scored: float
    home_away_conceded: float
    last5_form: float
    attack_defense: float


def calculate_first_half_score(
    home: FirstHalfTeamStats,
    away: FirstHalfTeamStats
):
    """Score sur 100 avec les pondérations validées."""
    for team in (home, away):
        for value in vars(team).values():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
                or not 0 <= value <= 100
            ):
                raise ValueError("All statistics must be finite numbers between 0 and 100")

    frequency = (
        (home.first_half_scored + away.first_half_scored) / 2
    ) * 0.30

    conceded = (
        (home.first_half_conceded + away.first_half_conceded) / 2
    ) * 0.25

    home_away = (
        home.home_away_scored
        + home.home_away_conceded
        + away.home_away_scored
        + away.home_away_conceded
    ) / 4 * 0.20

    form = ((home.last5_form + away.last5_form) / 2) * 0.15
    dynamics = ((home.attack_defense + away.attack_defense) / 2) * 0.10

    score = round(frequency + conceded + home_away + form + dynamics, 2)
    return {
        "score": score,
        "selected": score >= 75,
        "frequency": round(frequency, 2),
        "conceded": round(conceded, 2),
        "home_away": round(home_away, 2),
        "form": round(form, 2),
        "dynamics": round(dynamics, 2),
    }
