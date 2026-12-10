

from dataclasses import dataclass
from math import isfinite


@dataclass
class TeamStats:
    late_scored: float
    late_conceded: float
    home_away_scored: float
    home_away_conceded: float
    last5_form: float
    attack_defense: float

    def __post_init__(self):
        for name, value in vars(self).items():

            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} doit être un nombre")

            if not isfinite(value):
                raise ValueError(f"{name} doit être fini")

            if not 0 <= value <= 100:
                raise ValueError(f"{name} doit être entre 0 et 100")


def calculate_late_goal_score(
    home: TeamStats,
    away: TeamStats
):

    # 1. Fréquence des buts tardifs : 30 points
    frequency = (
        home.late_scored + away.late_scored
    ) / 2 * 0.30

    # 2. Buts tardifs encaissés : 25 points
    conceded = (
        home.late_conceded + away.late_conceded
    ) / 2 * 0.25

    # 3. Statistiques domicile / extérieur : 20 points
    home_away = (
        home.home_away_scored
        + away.home_away_scored
        + home.home_away_conceded
        + away.home_away_conceded
    ) / 4 * 0.20

    # 4. Forme des cinq derniers matchs : 15 points
    form = (
        home.last5_form + away.last5_form
    ) / 2 * 0.15

    # 5. Dynamique offensive et défensive : 10 points
    dynamics = (
        home.attack_defense + away.attack_defense
    ) / 2 * 0.10

    # Note finale sur 100
    score = round(
        frequency
        + conceded
        + home_away
        + form
        + dynamics,
        2
    )

    return {
        "score": score,
        "frequency": round(frequency, 2),
        "conceded": round(conceded, 2),
        "home_away": round(home_away, 2),
        "form": round(form, 2),
        "dynamics": round(dynamics, 2),
        "selected": score >= 75
    }

