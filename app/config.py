



from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # PitchAPI
    pitchapi_api_key: str = ""
    pitchapi_base_url: str = "https://api.pitchapi.dev/v1"

    # Requêtes HTTP
    request_timeout: float = 30.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
