# scratch test — run once manually
import asyncio
from app.services.email_service import send_invite_email

asyncio.run(send_invite_email(
    to_email="qinnydav.dev@gmail.com",
    token="testtoken123",
    invited_by_name="Test Lawyer"
))