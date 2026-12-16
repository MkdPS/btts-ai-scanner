
from typing import Literal
from pathlib import Path
from datetime import datetime, timezone
import base64
import json
import os
import secrets

from fastapi import Header

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# =====================================
# IMPORTATION DES MOTEURS
# =====================================

from .engine import btts_probability

from .first_half_engine import (
    FirstHalfTeamStats,
    calculate_first_half_score,
)

from .late_goal_engine import (
    TeamStats,
    calculate_late_goal_score,
)

# =====================================
# IMPORTATION PITCHAPI
# =====================================

from .data_normalizer import normalize_match_bundle
from .config import settings
from .scan_service import run_global_scan, get_latest_scan, history_status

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


# =====================================
# APPLICATION
# =====================================

app = FastAPI(
    title="Football AI Scanner",
    version="0.6.0",
    description="Automatic football match analysis API"
)


# =====================================
# ACCUEIL
# =====================================

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the user-facing dashboard."""
    dashboard_path = Path(__file__).with_name("dashboard.html")
    return HTMLResponse(
        dashboard_path.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/status")
async def api_status():
    return {
        "service": "Global Football Scanner",
        "status": "online",
        "scanners": ["BTTS", "First Half Goal", "Late Goal"],
        "results_endpoint": "/api/scan/results",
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
# NORMALISATION DES DONNEES PITCHAPI
# =====================================

@app.get("/api/test/normalize/{match_id}")
async def normalize_pitchapi_match(match_id: str):
    """Fetch and normalize one match; no historical scores are fabricated."""

    async def safe_call(func):
        try:
            return await func(match_id)
        except Exception as exc:
            return {"error": str(exc)}

    bundle = {
        "match": await safe_call(get_pitchapi_match),
        "advanced": await safe_call(get_pitchapi_match_advanced),
        "live": await safe_call(get_pitchapi_match_live),
        "stats": await safe_call(get_pitchapi_match_stats),
        "events": await safe_call(get_pitchapi_match_events),
    }

    return normalize_match_bundle(bundle)


# =====================================
# MOTEUR 1 - BTTS
# =====================================

class MatchStats(BaseModel):

    attack_home: float = Field(ge=0)
    defence_home: float = Field(ge=0)

    attack_away: float = Field(ge=0)
    defence_away: float = Field(ge=0)

    league_average: float = Field(gt=0)


@app.post("/api/model")
async def calculate_btts(
    payload: MatchStats
):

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
# MOTEUR 2 - FIRST HALF GOAL
# =====================================

class FirstHalfTeamInput(BaseModel):

    first_half_scored: float = Field(ge=0, le=100)
    first_half_conceded: float = Field(ge=0, le=100)

    home_away_scored: float = Field(ge=0, le=100)
    home_away_conceded: float = Field(ge=0, le=100)

    last5_form: float = Field(ge=0, le=100)
    attack_defense: float = Field(ge=0, le=100)


class FirstHalfRequest(BaseModel):

    home: FirstHalfTeamInput
    away: FirstHalfTeamInput


@app.post("/api/first-half/score")
async def calculate_first_half(
    payload: FirstHalfRequest
):

    try:

        home = FirstHalfTeamStats(
            **payload.home.model_dump()
        )

        away = FirstHalfTeamStats(
            **payload.away.model_dump()
        )

        result = calculate_first_half_score(
            home,
            away
        )

        return {
            "scanner": "First Half Goal AI Scanner",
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


# =====================================
# MOTEUR 3 - LATE GOAL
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
            "scanner": "Late Goal AI Scanner",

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



# =====================================
# SCANNER GLOBAL AUTOMATIQUE
# =====================================

@app.post("/api/scan/run")
async def trigger_global_scan(x_scan_token: str | None = Header(default=None)):
    """Protected endpoint called by the scheduled GitHub Actions workflow."""
    expected = settings.scan_trigger_token
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="SCAN_TRIGGER_TOKEN n'est pas configuré dans Render."
        )
    if not x_scan_token or not secrets.compare_digest(x_scan_token, expected):
        raise HTTPException(status_code=401, detail="Invalid scan trigger token.")
    try:
        return await run_global_scan()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Global scan failed: {exc}")


@app.get("/api/scan/results")
async def global_scan_results():
    result = await get_latest_scan()
    if result is None:
        return {
            "status": "not_run",
            "message": "Aucun scan n'a encore été exécuté depuis le dernier redémarrage du service.",
            "selections": [],
        }
    return result



@app.get("/api/scan/performance")
async def scan_performance():
    """Read the durable selection ledger published by GitHub Actions."""
    import httpx
    url = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/performance.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, headers={"Cache-Control": "no-cache"})
            if response.status_code == 404:
                return {"status": "empty", "summary": {}, "selections": [], "message": "Aucun historique de performance pour le moment."}
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=503, detail="Historique de performance temporairement indisponible.")



class LiveOddsCapture(BaseModel):
    match_id: str = Field(min_length=1, max_length=128)
    decimal_odds: float = Field(gt=1.0, le=1000)
    minute: int = Field(ge=1, le=130)
    score: str = Field(pattern=r"^\d{1,2}-\d{1,2}$")
    bookmaker: str = Field(min_length=1, max_length=80)
    capture_type: Literal["live_entry", "pre_validation_goal"] = "live_entry"
    captured_at: str | None = None


@app.post("/api/scan/performance/live-odds")
async def capture_live_odds(payload: LiveOddsCapture):
    """Append a manually observed, timestamped BTTS live price to the GitHub ledger."""
    token = os.getenv("SCANNER_RESULTS_GITHUB_TOKEN", "")
    if not token:
        raise HTTPException(
            status_code=503,
            detail="Le suivi durable des cotes nécessite SCANNER_RESULTS_GITHUB_TOKEN dans Render (accès Contents: Read and write).",
        )
    import httpx
    api_url = "https://api.github.com/repos/MkdPS/btts-ai-scanner/contents/performance.json"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    raw_url = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/performance.json"
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(raw_url, headers={"Cache-Control": "no-cache"})
            response.raise_for_status()
            database = response.json()
            rows = database.get("selections", [])
            target = next((row for row in rows if str(row.get("match_id")) == payload.match_id and row.get("scanner") == "BTTS"), None)
            if target is None:
                raise HTTPException(status_code=404, detail="Sélection BTTS introuvable dans l'historique.")
            timestamp = payload.captured_at or datetime.now(timezone.utc).isoformat()
            quote = {
                "decimal_odds": round(payload.decimal_odds, 3),
                "minute": payload.minute,
                "score": payload.score,
                "bookmaker": payload.bookmaker.strip(),
                "capture_type": payload.capture_type,
                "captured_at": timestamp,
                "source": "manual_user_capture",
            }
            target.setdefault("live_odds_quotes", []).append(quote)
            database.setdefault("audit_log", []).append({
                "event": "live_odds_captured",
                "at": timestamp,
                "match_id": payload.match_id,
                "scanner": "BTTS",
                "decimal_odds": quote["decimal_odds"],
                "minute": payload.minute,
                "score": payload.score,
                "capture_type": payload.capture_type,
                "bookmaker": quote["bookmaker"],
            })
            current = await client.get(api_url, headers=headers, params={"ref": "scanner-results"})
            current.raise_for_status()
            file_info = current.json()
            content = base64.b64encode(json.dumps(database, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")
            update = await client.put(api_url, headers=headers, json={
                "message": f"Record BTTS live odds for {payload.match_id}",
                "content": content,
                "sha": file_info["sha"],
                "branch": "scanner-results",
            })
            update.raise_for_status()
            return {"status": "saved", "quote": quote, "audit_event": "live_odds_captured"}
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=503, detail=f"Enregistrement GitHub impossible : {str(exc)[:300]}")


@app.get("/api/scan/backtest")
async def scan_backtest():
    """Read the latest leakage-safe historical walk-forward report."""
    import httpx
    url = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/backtest_report.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, headers={"Cache-Control": "no-cache"})
            if response.status_code == 404:
                return {
                    "status": "not_ready",
                    "message": "Le premier backtest sera disponible après la prochaine synchronisation historique complète.",
                    "markets": {},
                }
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=503, detail="Rapport de backtest temporairement indisponible.")


@app.get("/api/scan/history/status")
async def scan_history_status():
    return history_status()



@app.get("/api/scan/intelligence")
async def scan_intelligence():
    """Evidence-led quality report; never alters scanner scores or selections."""
    import httpx
    from .quality_intelligence import build_intelligence_report

    url = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/performance.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, headers={"Cache-Control": "no-cache"})
            if response.status_code == 404:
                ledger = {"selections": []}
            else:
                response.raise_for_status()
                ledger = response.json()
        latest = await get_latest_scan()
        return build_intelligence_report(ledger, latest)
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=503, detail="Rapport d'intelligence temporairement indisponible.")


class TradingSimulationRequest(BaseModel):
    side: Literal["BACK", "LAY"]
    entry_odds: float = Field(gt=1)
    stake: float = Field(gt=0)
    exit_odds: float = Field(gt=1)
    commission_percent: float = Field(default=0, ge=0, le=100)


@app.get("/api/scan/trading-tools")
async def scan_trading_tools():
    """Read-only trading journal and explainable GO/NO-GO report."""
    import httpx
    from .trading_tools import build_trading_report

    url = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/performance.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, headers={"Cache-Control": "no-cache"})
            if response.status_code == 404:
                ledger = {"selections": []}
            else:
                response.raise_for_status()
                ledger = response.json()
        latest = await get_latest_scan()
        return build_trading_report(ledger, latest)
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=503, detail="Outils trading temporairement indisponibles.")


@app.post("/api/scan/trading-tools/simulate")
async def simulate_paper_trade(payload: TradingSimulationRequest):
    """Calculate a paper-only Back/Lay hedge; never submits an exchange order."""
    from .trading_tools import simulate_trade
    try:
        return simulate_trade(payload.side, payload.entry_odds, payload.stake,
                              payload.exit_odds, payload.commission_percent)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
