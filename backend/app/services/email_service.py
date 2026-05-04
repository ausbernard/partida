import logging

import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"


async def send_feedback_email(from_user_email: str, feedback_type: str, message: str) -> bool:
    if not settings.resend_api_key:
        logger.warning("RESEND_API_KEY not set — skipping feedback email")
        return False

    type_label = "Bug Report" if feedback_type == "bug" else "Question"
    type_emoji = "🐛" if feedback_type == "bug" else "💬"

    html = f"""
    <div style="font-family:sans-serif;max-width:520px;margin:0 auto;padding:32px">
      <h2 style="font-size:20px;font-weight:600;color:#1a1a1a;margin-bottom:4px">
        {type_emoji} {type_label} — Beta Feedback
      </h2>
      <p style="color:#888;font-size:13px;margin-bottom:24px">From: {from_user_email}</p>
      <div style="background:#f5f5f3;border-radius:8px;padding:18px 20px;font-size:14px;
                  color:#333;line-height:1.7;white-space:pre-wrap">{message}</div>
    </div>
    """

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                RESEND_URL,
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": f"Partida <{settings.email_from}>",
                    "to": [settings.feedback_email],
                    "reply_to": from_user_email,
                    "subject": f"{type_emoji} [{type_label}] from {from_user_email}",
                    "html": html,
                },
            )
        if resp.status_code in (200, 201):
            logger.info(f"Feedback email sent | from={from_user_email} type={feedback_type}")
            return True
        logger.error(f"Resend error | status={resp.status_code} body={resp.text}")
        return False
    except Exception as e:
        logger.error(f"Feedback email failed | error={e}")
        return False


async def send_invite_email(to_email: str, token: str, invited_by_name: str) -> bool:
    if not settings.resend_api_key:
        logger.warning("RESEND_API_KEY not set — skipping invite email")
        return False

    invite_link = f"{settings.app_base_url}/invites/{token}"

    html = f"""
    <div style="font-family:sans-serif;max-width:480px;margin:0 auto;padding:32px">
      <h2 style="font-size:22px;font-weight:600;color:#1a1a1a">You've been invited to Partida</h2>
      <p style="color:#555;margin-top:8px">
        {invited_by_name} has invited you to join their household on Partida and track your
        move to Portugal together.
      </p>
      <a href="{invite_link}"
         style="display:inline-block;margin-top:24px;padding:12px 24px;background:#1a1a1a;
                color:#fff;border-radius:6px;text-decoration:none;font-size:14px">
        Accept invitation
      </a>
      <p style="color:#999;font-size:12px;margin-top:32px">
        This link expires in 3 days. If you didn't expect this email, you can ignore it.
      </p>
    </div>
    """

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                RESEND_URL,
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": f"Partida <{settings.email_from}>",
                    "to": [to_email],
                    "subject": f"{invited_by_name} invited you to Partida",
                    "html": html,
                },
            )
        if resp.status_code in (200, 201):
            logger.info(f"Invite email sent | to={to_email}")
            return True
        logger.error(f"Resend error | status={resp.status_code} body={resp.text}")
        return False
    except Exception as e:
        logger.error(f"Invite email failed | error={e}")
        return False
