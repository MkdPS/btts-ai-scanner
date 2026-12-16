import math


def btts_probability(
    attack_home,
    defence_home,
    attack_away,
    defence_away,
    league_average
):
    """Estimate BTTS using a simplified Poisson model (goals only)."""
    values = [
        attack_home,
        defence_home,
        attack_away,
        defence_away,
        league_average,
    ]

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        for value in values
    ):
        raise ValueError("Statistics must be finite numbers")

    if any(value < 0 for value in values):
        raise ValueError("Statistics must be non-negative")

    if league_average <= 0:
        raise ValueError("league_average must be greater than zero")

    lambda_home = (attack_home * defence_away) / league_average
    lambda_away = (attack_away * defence_home) / league_average

    probability = (
        (1 - math.exp(-lambda_home))
        * (1 - math.exp(-lambda_away))
    )
    return round(probability * 100, 2)
