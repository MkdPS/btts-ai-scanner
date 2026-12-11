

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import btts_probability

from .pitchapi import (
    extract_matches,
    get_pitchapi_date,
    get_pitchapi_leagues,
    get_pitchapi_match,
    get_pitchapi_match_advanced,
    get_pitchapi_match_live,
    get_pitchapi_match_stats,
    get_pitchapi_match_events,
)

from .late_goal_engine import (
    TeamStats,
    calculate_late_goal_score,
)


# =====================================
# APPLICATION
# =====================================

app = FastAPI(
    title="Football AI Scanner",
    version="0.5.0",
    description="Automatic football match analysis API"
)


# =====================================
# ACCUEIL
# =====================================

@app.get("/")
async def root():
    return {
        "service": "Football AI Scanner",
        "status": "online",
        "message": "Backend ready",
        "scanners": [
            "BTTS",
            "First Half Goal",
            "Late Goal"
        ]
    }


# =====================================
# SANTE DU SERVEUR
# =====================================

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "Football AI Scanner"
    }


# =====================================
# PITCHAPI - CHAMPIONNATS
# =====================================

@app.get("/api/pitchapi/leagues")
async def pitchapi_leagues():

    try:
        data = await get_pitchapi_leagues()

        return {
            "connected": True,
            "source": "PitchAPI",
            "data": data
        }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"PitchAPI error: {str(exc)}"
        )


# =====================================
# PITCHAPI - MATCHS AUTOMATIQUES PAR DATE
# =====================================

@app.get("/api/pitchapi/matches/{date}")
async def pitchapi_matches(
    date: str,
    status: str = "all"
):

    try:
        payload = await get_pitchapi_date(
            date,
            status
        )

        matches = extract_matches(payload)

        return {
            "connected": True,
            "source": "PitchAPI",
            "date": date,
            "status_filter": status,
            "matches_count": len(matches),
            "matches": matches
        }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"PitchAPI error: {str(exc)}"
        )


# =====================================
# PITCHAPI - TEST DES MATCHS
# =====================================

@app.get("/api/test/date/{date}")
async def test_pitchapi_date(date: str):

    try:
        payload = await get_pitchapi_date(
            date,
            status="all"
        )

        matches = extract_matches(payload)

        return {
            "connected": True,
            "date": date,
            "matches_count": len(matches),
            "matches": matches[:2]
        }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc)
        )


# =====================================
# PITCHAPI - INFORMATIONS SUPPLEMENTAIRES
# =====================================

@app.get("/api/test/match-extra/{match_id}")
async def test_match_extra(match_id: str):

    async def safe_call(func):

        try:
            return await func(match_id)

        except Exception as exc:
            return {
                "error": str(exc)
            }

    return {
        "match": await safe_call(
            get_pitchapi_match
        ),
        "advanced": await safe_call(
            get_pitchapi_match_advanced
        ),
        "live": await safe_call(
            get_pitchapi_match_live
        ),
        "stats": await safe_call(
            get_pitchapi_match_stats
        ),
        "events": await safe_call(
            get_pitchapi_match_events
        )
    }


# =====================================
# MOTEUR BTTS
# =====================================

class MatchStats(BaseModel):

    attack_home: float = Field(ge=0)
    defence_home: float = Field(ge=0)

    attack_away: float = Field(ge=0)
    defence_away: float = Field(ge=0)

    league_average: float = Field(gt=0)


@app.post("/api/model")
async def calculate_btts(payload: MatchStats):

    try:
        probability = btts_probability(
            **payload.model_dump()
        )

        return {
            "scanner": "BTTS",
            "btts_probability_percent": probability,
            "threshold_percent": 75,
            "qualifies": probability >= 75,
            "warning": "Experimental estimate. Not a guarantee."
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc)
        )


# =====================================
# MOTEUR BUT TARDIF
# =====================================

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
async def calculate_late_goal(
    payload: LateGoalRequest
):

    try:
        home = TeamStats(
            **payload.home.model_dump()
        )

        away = TeamStats(
            **payload.away.model_dump()
        )

        result = calculate_late_goal_score(
            home,
            away
        )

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

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc)
        )
