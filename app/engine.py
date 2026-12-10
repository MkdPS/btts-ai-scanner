
import math


def btts_probability(
    attack_home,
    defence_home,
    attack_away,
    defence_away,
    league_average
):
    """
    Estimation BTTS avec une formule de Poisson simplifiée.
    """

    values = [
        attack_home,
        defence_home,
        attack_away,
        defence_away,
        league_average
    ]

    if any(value is None or value < 0 for value in values):
        raise ValueError("Statistics must be non-negative")

    if league_average <= 0:
        raise ValueError("league_average must be greater than zero")

    lambda_home = (
        attack_home * defence_away
    ) / league_average

    lambda_away = (
        attack_away * defence_home
    ) / league_average

    probability = (
        (1 - math.exp(-lambda_home))
        * (1 - math.exp(-lambda_away))
    )

    return round(probability * 100, 2)

