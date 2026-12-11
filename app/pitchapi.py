

import os
import httpx

BASE_URL = "https://api.pitchapi.dev/v1"


async def pitchapi_get(endpoint, params=None):
    api_key = os.getenv("PITCHAPI_API_KEY")

    if not api_key:
        raise RuntimeError("PITCHAPI_API_KEY is missing")

    headers = {
        "X-API-KEY": api_key
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{BASE_URL}{endpoint}",
            headers=headers,
            params=params
        )

        response.raise_for_status()
        return response.json()


# 1. Championnats
async def get_pitchapi_leagues():
    return await pitchapi_get("/leagues")


# 2. Matchs d'une journée
async def get_pitchapi_date(date, status="all"):
    return await pitchapi_get(
        f"/date/{date}",
        params={"status": status}
    )


# 3. Matchs d'un championnat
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


# 4. Informations d'un match
async def get_pitchapi_match(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}"
    )


# 5. Statistiques du match et des mi-temps
async def get_pitchapi_match_stats(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/stats"
    )


# 6. Événements : buts, cartons, remplacements
async def get_pitchapi_match_events(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/events"
    )


# 7. Données en direct
async def get_pitchapi_match_live(match_id):
    return await pitchapi_get(
        f"/matches/{match_id}/live"
    )
