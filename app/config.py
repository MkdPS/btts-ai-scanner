


from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # FootyStats
    footystats_api_key: str = ""
    footystats_league_id: int = 1625
    footystats_season_id: int = 0

    # PitchAPI
    pitchapi_key: str = ""
    pitchapi_base_url: str = "https://api.pitchapi.dev"

    # Requêtes API
    request_timeout: float = 30.0

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()

