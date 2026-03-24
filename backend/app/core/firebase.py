import json
import firebase_admin
from firebase_admin import credentials
from app.core.config import settings

def init_firebase():
    # if not settings.firebase_credentials_json:
    #     print("⚠️  Firebase not configured — skipping init")
    #     return
    cred = credentials.Certificate(
        json.loads(settings.firebase_credentials_json)
    )
    firebase_admin.initialize_app(cred)