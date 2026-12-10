
import httpx

from .config import settings

BASE_URL = "https://api.football-data-api.com"


async def get_demo_league_table():
    url = f"{BASE_URL}/league-tables"

    params = {
        "key": settings.footystats_api_key,
        "league_id": settings.footystats_league_id,
    }

    headers = {
        "Accept": "application/json",
        "User-Agent": "BTTS-AI-Scanner/1.0",
    }

    async with httpx.AsyncClient(
        timeout=30.0,
        follow_redirects=True
    ) as client:
        response = await client.get(
            url,
            params=params,
            headers=headers
        )

        response.raise_for_status()

        return response.json()
