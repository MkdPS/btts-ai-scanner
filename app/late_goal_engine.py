

from dataclasses import dataclass


@dataclass
class TeamStats:
    late_scored: float
    late_conceded: float
    home_away_scored: float
    home_away_conceded: float
    last5_form: float
    attack_defense: float

    def validate(self):
        values = [
            self.late_scored,
            self.late_conceded,
            self.home_away_scored,
            self.home_away_conceded,
            self.last5_form,
            self.attack_defense,
        ]

        if any(value < 0 or value > 100 for value in values):
            raise ValueError(
                "All statistics must be between 0 and 100"
            )


def calculate_late_goal_score(
    home: TeamStats,
    away: TeamStats
):
    home.validate()
    away.validate()

    frequency = (
        (home.late_scored + away.late_scored) / 2
    ) * 0.30

    conceded = (
        (home.late_conceded + away.late_conceded) / 2
    ) * 0.25

    home_away = (
        (
            home.home_away_scored
            + home.home_away_conceded
            + away.home_away_scored
            + away.home_away_conceded
        ) / 4
    ) * 0.20

    form = (
        (home.last5_form + away.last5_form) / 2
    ) * 0.15

    dynamics = (
        (home.attack_defense + away.attack_defense) / 2
    ) * 0.10

    score = round(
        frequency + conceded + home_away
        + form + dynamics,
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

