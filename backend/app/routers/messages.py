import logging

from app.database import get_db
from app.dependencies import get_current_user, household_guard
from app.models import User, Household
from app.services.message_service import get_messages, mark_message_read, send_message
from fastapi import APIRouter, Depends, Form, Response
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# GET /households/{household_id}/messages 
# ============================================
@router.get("/households/{household_id}/messages")
async def get_all_messages(
    household_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    household: Household = Depends(household_guard)
):
    
    messages = await get_messages(db, household_id)

    logger.debug(f"Messages fetched | household_id={household_id} user_id={current_user.id} count={len(messages)}")

    return messages

# ============================================
# POST /households/{household_id}/messages
# ============================================
@router.post("/households/{household_id}/messages")
async def send(
    household_id: int,
    body: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    message_to_send = await send_message(db, household_id, body, sender_id=current_user.id)

    logger.info(f"Message sent | message_id={message_to_send.id} household_id={household_id} sender_id={current_user.id}")

    return message_to_send

# =============================================
# POST /households/{household_id}/messages/read
# =============================================
@router.post("/households/{household_id}/messages/read")
async def mark_read(
    household_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    
    await mark_message_read(db, household_id, current_user.id)

    logger.info(f"Message marked as read | household_id={household_id} reader_id={current_user.id}")

    return Response(
        status_code=200
    )

