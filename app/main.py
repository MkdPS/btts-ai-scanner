from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import btts_probability
from .footystats import get_demo_league_table


app = FastAPI(
    title="BTTS AI Scanner",
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "service": "BTTS AI Scanner",
        "status": "online",
        "message": "Backend ready"
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "BTTS AI Scanner"
    }


@app.get("/api/test/footystats")
async def test_footystats():

    try:
        data = await get_demo_league_table()

        return {
            "connected": True,
            "note": "Demo data only, not current fixtures.",
            "data": data
        }

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"FootyStats test failed: {exc}"
        )


class MatchStats(BaseModel):

    attack_home: float = Field(ge=0)
    defence_home: float = Field(ge=0)
    attack_away: float = Field(ge=0)
    defence_away: float = Field(ge=0)
    league_average: float = Field(gt=0)


@app.post("/api/model")
def calculate(payload: MatchStats):

    probability = btts_probability(
        **payload.model_dump()
    )

    return {
        "btts_probability_percent": probability,
        "threshold_percent": 75,
        "qualifies": probability >= 75,
        "warning": (
            "Experimental estimate, not yet calibrated "
            "or validated by historical backtesting."
        )
    }
