
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    footystats_api_key: str = ""
    footystats_league_id: int = 1625
    footystats_season_id: int = 0

    pitchapi_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()





