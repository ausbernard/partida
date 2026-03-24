import json

import firebase_admin
from app.core.config import settings
from firebase_admin import credentials


def init_firebase():
    print(f"DEBUG firebase_credentials_json is None: {settings.firebase_credentials_json is None}")

    if not settings.firebase_credentials_json:
        raise ValueError("FIREBASE_CREDENTIALS_JSON is not set")
    cred = credentials.Certificate(
        json.loads(settings.firebase_credentials_json)
    )
    firebase_admin.initialize_app(cred)