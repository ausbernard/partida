# email_service.py

import httpx
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

async def send_invite_email(to_email: str, token: str, invited_by_name: str) -> bool:
    link = f"{settings.app_base_url}/invite/{token}"

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": settings.email_from,
                    "to": [to_email],
                    "subject": "You've been invited to Partida",
                    "html": f"""
                        <p>Hello,</p>
                        <p>You have been invited by <strong>{invited_by_name}</strong> to join Partida, a secure platform for managing your immigration case.</p>
                        <p><a href="{link}" style="background-color: #4CAF50; color: white; padding: 10px 20px; border-radius: 5px; text-decoration: none;">Accept Your Invitation</a></p>
                        <p>This link expires in 7 days. If you did not expect this invitation, you can ignore this email.<br></p>
                        <p>Partida</p>
                    """
                },
            )
            response.raise_for_status()
            logger.info(f"Invite email sent | to={to_email}")
            return True

    except httpx.HTTPError as e:
        logger.warning(f"Invite email failed | to={to_email} error={e}")
        return False