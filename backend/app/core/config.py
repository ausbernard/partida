from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    firebase_credentials_json: Optional[str] = None
    database_url: str
    environment: str = "development"
    
    class Config:
        env_file = ".env"

settings = Settings()