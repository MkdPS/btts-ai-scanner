from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    footystats_api_key: str = "example"
    footystats_league_id: int = 1625

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
