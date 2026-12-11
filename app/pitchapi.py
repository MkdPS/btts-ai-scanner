
import os
import httpx

BASE_URL = "https://api.pitchapi.dev/v1"


async def get_pitchapi_leagues():
    api_key = os.getenv("PITCHAPI_API_KEY")

    if not api_key:
        raise RuntimeError("PITCHAPI_API_KEY is missing")

    headers = {
        "X-API-KEY": api_key
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{BASE_URL}/leagues",
            headers=headers
        )

        response.raise_for_status()
        return response.json()
