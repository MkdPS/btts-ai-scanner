




import httpx
from typing import Any, Optional

from .config import settings


# ==========================================
# CONFIGURATION PITCHAPI
# ==========================================

RAW_BASE_URL = settings.pitchapi_base_url.rstrip("/")

# Ajout automatique de /v1 sans duplication
BASE_URL = (
    RAW_BASE_URL
    if RAW_BASE_URL.endswith("/v1")
    else f"{RAW_BASE_URL}/v1"
)

TIMEOUT = settings.request_timeout


# ==========================================
# ERREURS PERSONNALISEES
# ==========================================

class PitchAPIError(Exception):
    """Erreur de communication avec PitchAPI."""
    pass


# ==========================================
# CONNEXION GENERALE
# ==========================================

async def pitchapi_get(
    endpoint: str,
    params: Optional[dict] = None
) -> Any:

    api_key = settings.pitchapi_api_key

    if not api_key:
        raise PitchAPIError(
            "PITCHAPI_API_KEY est absente dans Render."
        )

    url = f"{BASE_URL}/{endpoint.lstrip('/')}"

    headers = {
        "X-API-KEY": api_key,
        "Accept": "application/json"
    }

    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT
        ) as client:

            response = await client.get(
                url,
                headers=headers,
                params=params
            )

            if response.status_code >= 400:
                raise PitchAPIError(
                    f"PitchAPI HTTP {response.status_code} "
                    f"sur {url}. "
                    f"Détail : {response.text[:2000]}"
                )

            try:
                return response.json()

            except ValueError as exc:
                raise PitchAPIError(
                    "Réponse PitchAPI JSON invalide."
                ) from exc

    except httpx.TimeoutException as exc:
        raise PitchAPIError(
            "Délai de connexion PitchAPI dépassé."
        ) from exc

    except httpx.HTTPError as exc:
        raise PitchAPIError(
            f"Erreur réseau PitchAPI : {str(exc)}"
        ) from exc


# ==========================================
# EXTRACTION DES MATCHS
# ==========================================

def extract_matches(payload: Any) -> list:
    """
    Extrait les matchs depuis les différentes
    structures JSON possibles de PitchAPI.
    """

    if isinstance(payload, list):
        return [
            item for item in payload
            if isinstance(item, dict)
        ]

    if not isinstance(payload, dict):
        return []

    matches = payload.get("matches")

    if isinstance(matches, list):
        return [
            item for item in matches
            if isinstance(item, dict)
        ]

    for key in (
        "data",
        "result",
        "results",
        "response",
        "payload"
    ):

        nested = payload.get(key)

        if isinstance(nested, (dict, list)):
            result = extract_matches(nested)

            if result:
                return result

    return []


# ==========================================
# CHAMPIONNATS
# ==========================================

async def get_pitchapi_leagues():

    return await pitchapi_get(
        "/leagues"
    )


# ==========================================
# MATCHS PAR DATE
# ==========================================

async def get_pitchapi_date(
    date: str,
    status: str = "all"
):

    return await pitchapi_get(
        f"/date/{date}",
        params={
            "status": status
        }
    )


# ==========================================
# MATCHS PAR CHAMPIONNAT
# ==========================================

async def get_pitchapi_league_matches(
    league_id: str,
    season: Optional[str] = None,
    status: str = "all"
):

    params = {
        "status": status
    }

    if season:
        params["season"] = season

    return await pitchapi_get(
        f"/leagues/{league_id}/matches",
        params=params
    )


# ==========================================
# INFORMATIONS D'UN MATCH
# ==========================================

async def get_pitchapi_match(
    match_id: str
):

    return await pitchapi_get(
        f"/matches/{match_id}"
    )


# ==========================================
# STATISTIQUES DU MATCH
# ==========================================

async def get_pitchapi_match_stats(
    match_id: str
):

    return await pitchapi_get(
        f"/matches/{match_id}/stats"
    )


# ==========================================
# EVENEMENTS DU MATCH
# ==========================================

async def get_pitchapi_match_events(
    match_id: str
):

    return await pitchapi_get(
        f"/matches/{match_id}/events"
    )


# ==========================================
# CONFRONTATIONS DIRECTES
# ==========================================

async def get_pitchapi_match_h2h(
    match_id: str
):

    return await pitchapi_get(
        f"/matches/{match_id}/h2h"
    )


# ==========================================
# STATISTIQUES AVANCEES
# ==========================================

async def get_pitchapi_match_advanced(
    match_id: str
):

    return await pitchapi_get(
        f"/matches/{match_id}/advanced"
    )


# ==========================================
# DONNEES EN DIRECT
# ==========================================

async def get_pitchapi_match_live(
    match_id: str
):

    return await pitchapi_get(
        f"/matches/{match_id}/live"
    )
