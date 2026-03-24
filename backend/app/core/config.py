from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    firebase_credentials_json: Optional[str] = None
    database_url: str
    environment: str = "development"
    session_cookie_secure: bool = False
    session_cookie_max_age: int = 1209600

    model_config = SettingsConfigDict(
        env_file=(".env.dev", ".env.prod"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

settings = Settings()