# email_service.py

import logging

import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)

async def send_invite_email(
    to_email: str,
    token: str,
    invited_by_name: str,
    personal_message: str = "",
) -> bool:
    link = f"{settings.app_base_url}/invite/{token}"
    personal_block = (
        f'<p style="background:#f5f3ef;border-left:3px solid #c8c4bc;padding:10px 14px;'
        f'border-radius:4px;font-style:italic;color:#555;">{personal_message}</p>'
        if personal_message else ""
    )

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
                    "subject": f"{invited_by_name} invited you to Partida",
                    "html": f"""
                        <div style="font-family:sans-serif;max-width:480px;margin:0 auto;color:#1c1b18;">
                        <p>Hello,</p>
                        <p><strong>{invited_by_name}</strong> has invited you to join <strong>Partida</strong> — a secure platform to manage your immigration case together.</p>
                        {personal_block}
                        <p style="margin:24px 0;">
                          <a href="{link}" style="background:#1c1b18;color:#fff;padding:11px 22px;border-radius:7px;text-decoration:none;font-weight:500;">Accept invitation →</a>
                        </p>
                        <p style="font-size:12px;color:#888;">This link expires in 7 days. If you weren't expecting this, you can safely ignore it.</p>
                        <p style="font-size:12px;color:#aaa;">Partida</p>
                        </div>
                    """
                },
            )
            response.raise_for_status()
            logger.info(f"Invite email sent | to={to_email}")
            return True

    except httpx.HTTPError as e:
        logger.warning(f"Invite email failed | to={to_email} error={e}")
        return False