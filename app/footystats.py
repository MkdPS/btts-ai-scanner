import httpx

from .config import settings


BASE_URL = "https://api.football-data-api.com"


async def get_league_table():

    params = {
    "key": settings.footystats_api_key,
    "season_id": settings.footystats_season_id
}

    async with httpx.AsyncClient(timeout=20) as client:

        response = await client.get(
            f"{BASE_URL}/league-tables",
            params=params
        )

        response.raise_for_status()

        return response.json()
