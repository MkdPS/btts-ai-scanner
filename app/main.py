
from typing import Literal
from pathlib import Path
from datetime import datetime, timedelta, timezone
import base64
import json
import os
import secrets

from fastapi import Header, Query

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# =====================================
# IMPORTATION DES MOTEURS
# =====================================

from .engine import btts_probability
from .team_goal_experiment import load_report as load_team_goal_report
from .ldem_report import load_report as load_ldem_report

from .first_half_engine import (
    FirstHalfTeamStats,
    calculate_first_half_score,
)

from .late_goal_engine import (
    TeamStats,
    calculate_late_goal_score,
)
from .late_goal_timing_engine import (
    TeamStats as LateGoalTimingTeamStats,
    calculate_late_goal_timing_score,
)

# =====================================
# IMPORTATION PITCHAPI
# =====================================

from .data_normalizer import normalize_match_bundle
from .config import settings
from .scan_service import run_global_scan, get_latest_scan, history_status, ACTIVE_SCANNERS, PAUSED_SCANNERS
from .recurrence_engine import build_global_recurrence, build_recurrence_fixtures
from .directional_recurrence import build_directional_watchlist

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
    dashboard_path = Path(__file__).with_name("focus_dashboard.html")
    return HTMLResponse(
        dashboard_path.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/focus")
def focus_results():
    from .focus_report import load_focus
    return load_focus()


@app.get("/research", response_class=HTMLResponse)
async def research_dashboard():
    """Retain the detailed research workspace outside the simplified home."""
    return HTMLResponse(
        Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/research/ldem", response_class=HTMLResponse)
async def academy_ldem_dashboard():
    return HTMLResponse(
        Path(__file__).with_name("academy_ldem.html").read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/experimental/academy")
def academy_research():
    from .academy_report import load_report
    try:
        return load_report()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(status_code=503, detail="Audit Academy v2 indisponible")


@app.get("/api/experimental/ldem")
def experimental_ldem():
    return load_ldem_report()


@app.get("/api/experimental/team-goal")
def experimental_team_goal():
    return load_team_goal_report()

@app.get("/research/team-goal-a", response_class=HTMLResponse)
async def team_goal_a_dashboard():
    """Independent version A; no production scanner or odds writes."""
    return HTMLResponse(
        Path(__file__).with_name("team_goal_a.html").read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/experimental/team-goal-a")
def experimental_team_goal_a():
    path = Path(__file__).resolve().parents[1] / "experiments" / "team_goal_a" / "report.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("version") != "team-goal-A-1" or report.get("mode") != "experimental" or report.get("production_selections") != 0:
            raise ValueError("invalid version A report")
        return report
    except (OSError, ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=503, detail="Rapport version A indisponible")



@app.get("/api/experimental/team-goal-a/documentary")
def experimental_team_goal_a_documentary():
    """Frozen research evidence, never read by the production scanner."""
    path = Path(__file__).resolve().parents[1] / "experiments" / "team_goal_a" / "documentary_report.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("schema") != "team-goal-a-documentary-report-v1" or report.get("mode") != "documentary_only" or report.get("production_selections") != 0 or report.get("strict_added") != 0:
            raise ValueError("invalid documentary report")
        return report
    except (OSError, ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=503, detail="Registre documentaire indisponible")


@app.get("/api/experimental/context")
def experimental_context():
    """Frozen contextual audit; not a prediction or selection feed."""
    path = Path(__file__).resolve().parents[1] / "experiments" / "team_goal_a" / "context_report.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("schema") != "context-audit-v1" or report.get("mode") != "descriptive_proxy" or report.get("production_selections") != 0:
            raise ValueError("invalid contextual audit")
        return report
    except (OSError, ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=503, detail="Audit contextuel indisponible")


@app.get("/api/experimental/team-goal-a/prospective")
async def experimental_team_goal_a_prospective():
    """Source-reviewed prospective observations; independent of production."""
    import httpx
    from experiments.team_goal_a.prospective import BRANCH_URL, build_report
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            response = await client.get(BRANCH_URL)
            response.raise_for_status()
            return build_report(response.json())
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
        raise HTTPException(status_code=503, detail="Registre prospectif indisponible ou invalide")


@app.get("/api/status")
async def api_status():
    return {
        "service": "Global Football Scanner",
        "status": "online",
        "scanners": sorted(ACTIVE_SCANNERS),
        "paused_scanners": sorted(PAUSED_SCANNERS),
        "experimental_methods": ["+0,5 TOP", "BTTS LDEM"],
        "independent_modules": ["Global Team Recurrence"],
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
# MOTEUR 4 - LATE GOAL TIMING (EXPERIMENTAL)
# =====================================

class LateGoalTimingTeamInput(BaseModel):
    late_scored: float = Field(ge=0, le=100)
    late_conceded: float = Field(ge=0, le=100)
    home_away_scored: float = Field(ge=0, le=100)
    home_away_conceded: float = Field(ge=0, le=100)
    last5_form: float = Field(ge=0, le=100)


class LateGoalTimingRequest(BaseModel):
    home: LateGoalTimingTeamInput
    away: LateGoalTimingTeamInput
    minute: int = Field(ge=75, le=100)
    stoppage_time_elapsed: int | None = Field(default=None, ge=0, le=30)
    stoppage_time_total: int | None = Field(default=None, ge=0, le=30)


@app.post("/api/late-goal-timing/score")
async def calculate_late_goal_timing(payload: LateGoalTimingRequest):
    """Experimental live-only timing score; points are not probabilities."""
    try:
        result = calculate_late_goal_timing_score(
            LateGoalTimingTeamStats(**payload.home.model_dump()),
            LateGoalTimingTeamStats(**payload.away.model_dump()),
            minute=payload.minute,
            stoppage_time_elapsed=payload.stoppage_time_elapsed,
            stoppage_time_total=payload.stoppage_time_total,
        )
        return {
            "scanner": "Late Goal Timing AI",
            "experimental": True,
            "unit": "points_out_of_100",
            "threshold": 75,
            "odds_included": False,
            **result,
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))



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
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Invalid performance ledger")
            from .prospective_audit import build_prospective_audit
            data["prospective_audit"] = build_prospective_audit(data)
            return data
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=503, detail="Historique de performance temporairement indisponible.")



class LiveOddsCapture(BaseModel):
    match_id: str = Field(min_length=1, max_length=128)
    decimal_odds: float = Field(gt=1.0, le=1000)
    minute: int = Field(ge=1, le=130)
    score: str = Field(pattern=r"^\d{1,2}-\d{1,2}$")
    bookmaker: str = Field(min_length=1, max_length=80)
    # Manual captures are live observations only. Retrospective pre-goal quotes
    # are reserved for provider snapshots and cannot be submitted by the browser.
    capture_type: Literal["live_entry"] = "live_entry"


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
            if target.get("status") not in {"pending", None}:
                raise HTTPException(status_code=409, detail="Cette sélection est déjà terminée : aucune nouvelle cote live ne peut être ajoutée.")
            selected_at = target.get("selected_at")
            if selected_at:
                try:
                    selected_stamp = datetime.fromisoformat(str(selected_at).replace("Z", "+00:00"))
                    if selected_stamp.tzinfo is None:
                        selected_stamp = selected_stamp.replace(tzinfo=timezone.utc)
                    if selected_stamp > datetime.now(timezone.utc):
                        raise HTTPException(status_code=409, detail="Horodatage de sélection incohérent.")
                except ValueError:
                    raise HTTPException(status_code=409, detail="Horodatage de sélection invalide : capture refusée.")
            # Timestamp is generated by the server; clients cannot backdate a quote.
            timestamp = datetime.now(timezone.utc).isoformat()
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


# =====================================
# MODULE INDEPENDANT - RECURRENCES MONDIALES
# =====================================

@app.get("/api/recurrence/teams")
async def global_team_recurrence():
    """Descriptive team recurrence rankings; does not alter scanner scores."""
    from .scan_service import load_history_cache
    return build_global_recurrence(load_history_cache())


@app.get("/api/recurrence/fixtures")
async def global_recurrence_fixtures(
    market: Literal["first_half", "late_goal"] = "first_half",
    window: int = Query(default=10, ge=10, le=20, multiple_of=10),
    metric: Literal["scored_rate", "conceded_rate", "involvement_rate"] = "scored_rate",
):
    """Cross-reference upcoming fixtures with verified recent team recurrence."""
    from .scan_service import load_history_cache
    cache = load_history_cache()
    if not cache.get("available"):
        return {
            "status": "history_missing",
            "message": "Le cache historique doit être synchronisé avant de croiser les récurrences.",
            "fixtures_checked": 0,
            "candidates_count": 0,
            "fixtures": [],
        }

    now = datetime.now(timezone.utc)
    fixtures = []
    errors = []
    for offset in range(7):
        fixture_date = (now.date() + timedelta(days=offset)).isoformat()
        try:
            payload = await get_pitchapi_date(fixture_date, status="all")
            day_matches = extract_matches(payload)
            fixtures.extend(
                match for match in day_matches
                if str(match.get("status") or "").lower().replace("-", "_").replace(" ", "_")
                in {"not_started", "scheduled", "upcoming", "fixture"}
            )
        except Exception as exc:
            errors.append({"date": fixture_date, "error": str(exc)})

    result = build_recurrence_fixtures(fixtures, cache, market, window, metric)
    # Separate directional watchlist. The historical 70/100 descriptive radar
    # remains unchanged; no official selections or live results are mixed.
    result["directional_watchlist"] = build_directional_watchlist(
        fixtures, cache, window, datetime.now(timezone.utc), market
    )
    result["date_from_utc"] = now.date().isoformat()
    result["date_to_utc"] = (now.date() + timedelta(days=6)).isoformat()
    result["source"] = "PitchAPI + historical event cache"
    result["history_generated_at"] = cache.get("generated_at")
    result["errors"] = errors
    return result


