


from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    footystats_api_key: str = "example"
    footystats_season_id: int = 2012

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()

