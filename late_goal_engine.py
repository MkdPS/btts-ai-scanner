
from dataclasses import dataclass


@dataclass
class TeamStats:
    late_scored: float
    late_conceded: float
    home_away_scored: float
    home_away_conceded: float
    last5_form: float
    attack_defense: float


def clamp(value):
    return max(0, min(100, value))


def calculate_late_goal_score(home, away):

    # 1. Fréquence des buts tardifs : 30 points
    frequency = (
        home.late_scored + away.late_scored
    ) / 2 * 30 / 100

    # 2. Fréquence des buts tardifs encaissés : 25 points
    conceded = (
        home.late_conceded + away.late_conceded
    ) / 2 * 25 / 100

    # 3. Domicile / extérieur : 20 points
    home_away = (
        home.home_away_scored
        + away.home_away_scored
        + home.home_away_conceded
        + away.home_away_conceded
    ) / 4 * 20 / 100

    # 4. Forme des cinq derniers matchs : 15 points
    form = (
        home.last5_form + away.last5_form
    ) / 2 * 15 / 100

    # 5. Dynamique offensive et défensive : 10 points
    dynamics = (
        home.attack_defense + away.attack_defense
    ) / 2 * 10 / 100

    score = round(
        frequency + conceded + home_away
        + form + dynamics, 2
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
