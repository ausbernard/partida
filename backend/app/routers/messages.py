import asyncio
import json
import logging

from app.database import get_db
from app.dependencies import get_current_user, household_guard
from app.models import Household, User
from app.services.message_service import (
    get_messages_cursor,
    mark_message_read,
    send_message,
)
from app.sse import broadcast, subscribe, unsubscribe
from fastapi import APIRouter, Depends, Form, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# GET /households/{household_id}/messages 
# ============================================
@router.get("/households/{household_id}/messages")
async def get_messages(
    household_id: int,
    cursor: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    household: Household = Depends(household_guard)
):
    
    messages = await get_messages_cursor(db, household_id, cursor=cursor)

    logger.debug(f"Messages fetched | household_id={household_id} user_id={current_user.id} count={len(messages['messages'])}")

    return messages

# ============================================
# GET /households/{household_id}/messages/stream
# ============================================
@router.get("/households/{household_id}/messages/stream")
async def message_stream(
    household_id: int,
    db: AsyncSession = Depends(get_db),
    household: Household = Depends(household_guard)
):
    q = subscribe(household_id)

    async def event_generator():
        try:
            while True:
                message = await q.get()
                yield f"data: {json.dumps(message, default=str)}\n\n"
        except asyncio.CancelledError:
            unsubscribe(household_id, q)
            raise
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

# ============================================
# POST /households/{household_id}/messages
# ============================================
@router.post("/households/{household_id}/messages")
async def send(
    household_id: int,
    body: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    household: Household = Depends(household_guard),
):
    message_to_send = await send_message(db, household_id, body, sender_id=current_user.id)

    await broadcast(household_id, message_to_send.to_dict())

    logger.info(f"Message sent | message_id={message_to_send.id} household_id={household_id} sender_id={current_user.id}")

    return message_to_send.to_dict()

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

