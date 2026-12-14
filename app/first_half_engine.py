
from dataclasses import dataclass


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
    """
    First Half Goal AI Scanner.

    Score sur 100 :
    - 30 points : fréquence des buts en première mi-temps
    - 25 points : fréquence des buts encaissés en première mi-temps
    - 20 points : statistiques domicile / extérieur
    - 15 points : forme des 5 derniers matchs
    - 10 points : dynamique offensive et défensive
    """

    teams = [home, away]

    for team in teams:
        values = [
            team.first_half_scored,
            team.first_half_conceded,
            team.home_away_scored,
            team.home_away_conceded,
            team.last5_form,
            team.attack_defense
        ]

        if any(
            value is None or not 0 <= value <= 100
            for value in values
        ):
            raise ValueError(
                "All statistics must be between 0 and 100"
            )

    frequency = (
        (home.first_half_scored +
         away.first_half_scored) / 2
    ) * 0.30

    conceded = (
        (home.first_half_conceded +
         away.first_half_conceded) / 2
    ) * 0.25

    home_away = (
        home.home_away_scored
        + home.home_away_conceded
        + away.home_away_scored
        + away.home_away_conceded
    ) / 4 * 0.20

    form = (
        (home.last5_form +
         away.last5_form) / 2
    ) * 0.15

    dynamics = (
        (home.attack_defense +
         away.attack_defense) / 2
    ) * 0.10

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
        "selected": score >= 75,
        "frequency": round(frequency, 2),
        "conceded": round(conceded, 2),
        "home_away": round(home_away, 2),
        "form": round(form, 2),
        "dynamics": round(dynamics, 2)
    }
