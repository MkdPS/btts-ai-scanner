


import os
import httpx

BASE_URL = "https://api.pitchapi.dev/v1"
TIMEOUT = 30.0


# =====================================
# CONNEXION PITCHAPI
# =====================================

async def pitchapi_get(endpoint, params=None):
    api_key = os.getenv("PITCHAPI_API_KEY")

    if not api_key:
        raise RuntimeError("PITCHAPI_API_KEY is missing")

    headers = {
        "X-API-KEY": api_key
    }

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.get(
            f"{BASE_URL}{endpoint}",
            headers=headers,
            params=params
        )

        response.raise_for_status()
        return response.json()


# =====================================
# EXTRACTION CENTRALISEE DES MATCHS
# =====================================

def extract_matches(payload):
    """
    Extrait les matchs même si PitchAPI
    utilise plusieurs niveaux d'imbrication.
    """

    if isinstance(payload, list):
        return payload

    if not isinstance(payload, dict):
        return []

    matches = payload.get("matches")

    if isinstance(matches, list):
        return matches

    data = payload.get("data")

    if isinstance(data, dict):
        return extract_matches(data)

    return []


# =====================================
# CHAMPIONNATS
# =====================================

async def get_pitchapi_leagues():
    return await pitchapi_get("/leagues")


# =====================================
# MATCHS PAR DATE
# =====================================

async def get_pitchapi_date(date, status="all"):
    return await pitchapi_get(
        f"/date/{date}",
        params={"status": status}
    )


# =====================================
# MATCHS PAR CHAMPIONNAT
# =====================================

async def get_pitchapi_league_matches(
    league_id,
    season=None,
    status="all"
):
    params = {"status": status}

    if season:
        params["season"] = season

    return await pitchapi_get(
        f"/leagues/{league_id}/matches",
        params=params
    )


# =====================================
# INFORMATIONS D'UN MATCH
# =====================================

async def get_pitchapi_match(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}"
    )


# =====================================
# STATISTIQUES DU MATCH
# =====================================

async def get_pitchapi_match_stats(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/stats"
    )


# =====================================
# EVENEMENTS ET MINUTES DES BUTS
# =====================================

async def get_pitchapi_match_events(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/events"
    )


# =====================================
# CONFRONTATIONS DIRECTES
# =====================================

async def get_pitchapi_match_h2h(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/h2h"
    )


# =====================================
# STATISTIQUES AVANCEES
# =====================================

async def get_pitchapi_match_advanced(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/advanced"
    )


# =====================================
# DONNEES EN DIRECT
# =====================================

async def get_pitchapi_match_live(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/live"
    )

async def get_pitchapi_match_live(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/live"
    )

