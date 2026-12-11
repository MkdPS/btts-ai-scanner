from .pitchapi import (
    get_pitchapi_match_advanced,
    get_pitchapi_match_live
)
from .pitchapi import extract_matches
from .pitchapi import (
    get_pitchapi_match,
    get_pitchapi_match_stats,
    get_pitchapi_match_events
)

from .pitchapi import get_pitchapi_date
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import btts_probability
from .pitchapi import get_pitchapi_leagues
from .late_goal_engine import (
    TeamStats,
    calculate_late_goal_score
)

app = FastAPI(
    title="Football AI Scanner",
    version="0.4.0"
)


@app.get("/")
def root():
    return {
        "service": "Football AI Scanner",
        "status": "online",
        "message": "Backend ready"
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "Football AI Scanner"
    }





# TEST PITCHAPI




@app.get("/api/test/match-extra/{match_id}")
async def test_match_extra(match_id: str):

    async def safe_call(func):
        try:
            return await func(match_id)
        except Exception as exc:
            return {"error": str(exc)}

    return {
        "advanced": await safe_call(
            get_pitchapi_match_advanced
        ),
        "live": await safe_call(
            get_pitchapi_match_live
        )
    }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"PitchAPI matches test failed: {exc}"
        )








# ANCIEN MOTEUR BTTS
class MatchStats(BaseModel):
    attack_home: float = Field(ge=0)
    defence_home: float = Field(ge=0)
    attack_away: float = Field(ge=0)
    defence_away: float = Field(ge=0)
    league_average: float = Field(gt=0)


@app.post("/api/model")
def calculate_btts(payload: MatchStats):
    probability = btts_probability(
        **payload.model_dump()
    )

    return {
        "btts_probability_percent": probability,
        "threshold_percent": 75,
        "qualifies": probability >= 75,
        "warning": "Experimental estimate."
    }

@app.get("/api/test/match-extra/{match_id}")
async def test_match_extra(match_id: str):

    async def safe_call(func):
        try:
            return await func(match_id)
        except Exception as exc:
            return {"error": str(exc)}

    return {
        "advanced": await safe_call(
            get_pitchapi_match_advanced
        ),
        "live": await safe_call(
            get_pitchapi_match_live
        )
    }


# ANCIEN MOTEUR BTTS


# NOUVEAU MOTEUR LATE GOAL
class TeamStatsInput(BaseModel):
    late_scored: float = Field(ge=0, le=100)
    late_conceded: float = Field(ge=0, le=100)
    home_away_scored: float = Field(ge=0, le=100)
    home_away_conceded: float = Field(ge=0, le=100)
    last5_form: float = Field(ge=0, le=100)
    attack_defense: float = Field(ge=0, le=100)


class LateGoalRequest(BaseModel):
    home: TeamStatsInput
    away: TeamStatsInput
    minute: int = Field(ge=75, le=130)
    status: Literal["live"]


@app.post("/api/late-goal/score")
def calculate_late_goal(payload: LateGoalRequest):
    home = TeamStats(**payload.home.model_dump())
    away = TeamStats(**payload.away.model_dump())

    result = calculate_late_goal_score(home, away)

    return {
        "service": "Late Goal AI Scanner",
        "minute": payload.minute,
        "status": payload.status,
        "score_out_of_100": result["score"],
        "selected": result["selected"],
        "threshold": 75,
        "breakdown": {
            "frequency": result["frequency"],
            "conceded": result["conceded"],
            "home_away": result["home_away"],
            "form": result["form"],
            "dynamics": result["dynamics"]
        }
    }

@app.get("/api/test/match-extra/{match_id}")
async def test_match_extra(match_id: str):

    async def safe_call(func):
        try:
            return await func(match_id)
        except Exception as exc:
            return {"error": str(exc)}

    return {
        "advanced": await safe_call(
            get_pitchapi_match_advanced
        ),
        from .pitchapi import (
    get_pitchapi_match_advanced,
    get_pitchapi_match_live
)
        "live": await safe_call(
            get_pitchapi_match_live
        )
    }

