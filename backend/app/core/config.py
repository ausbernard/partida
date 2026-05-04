import os
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Settings(BaseSettings):
    # ── Server-side Firebase (service account) ────────────────────────────────
    # Used by firebase-admin to verify tokens server-side.
    # Value is the entire JSON credential blob as a string.
    firebase_credentials_json: Optional[str] = None
    
    # ── Client-side Firebase (public config) ──────────────────────────────────
    # These are passed to the login template so the browser can initialise
    # the Firebase JS SDK. They are NOT secret — Firebase intentionally makes
    # these public. Security is enforced by Firebase Auth rules, not by hiding
    # these values.
    firebase_api_key: str = ""
    firebase_auth_domain: str = ""
    firebase_project_id: str = ""
    firebase_storage_bucket: str = ""
    firebase_messaging_sender_id: str = ""
    firebase_app_id: str = ""
    
    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str
    
     # ── App ───────────────────────────────────────────────────────────────────
    firebase_config: Optional[str] = None
    environment: str = "development"
    session_cookie_secure: bool = False
    session_cookie_max_age: int = 1209600

    # ── Email (Resend) ────────────────────────────────────────────────────────
    resend_api_key: str = ""
    app_base_url: str = "http://localhost:8000"
    email_from: str = "onboarding@resend.dev"
    feedback_email: str = ""

    model_config = SettingsConfigDict(
        env_file=(
            os.path.join(_BACKEND_DIR, ".env.dev"),
            os.path.join(_BACKEND_DIR, ".env.prod"),
        ),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

settings = Settings()