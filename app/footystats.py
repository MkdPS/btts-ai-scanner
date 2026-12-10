

import httpx

from .config import settings

BASE_URL = "https://api.football-data-api.com"


async def get_demo_league_table():
    url = f"{BASE_URL}/league-tables"

    params = {
        "key": settings.footystats_api_key,
        "season_id": settings.footystats_season_id,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url, params=params)

        if response.status_code != 200:
            return {
                "success": False,
                "status_code": response.status_code,
                "error": response.text[:1000],
            }

        return response.json()

