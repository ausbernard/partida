# app/services/message_service.py
"""Send and retrieve messages between lawyer and client."""

import logging
from datetime import datetime, timezone

from app.models import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

async def get_messages(
    db: AsyncSession,
    household_id: int,
) -> list[Message]:
    
    results = await db.execute(
        select(Message)
        .where(Message.household_id == household_id)
        .order_by(Message.created_at.asc())
    )

    messages = results.scalars().all()

    logger.info(f"Fetched messages | household_id={household_id}")

    return messages

async def send_message(
    db: AsyncSession,
    household_id: int,
    body: str,
    sender_id: int,
) -> Message:
    
    message = Message(
        household_id = household_id,
        sender_id = sender_id,
        body = body,
        is_read = False,
        created_at = datetime.now(timezone.utc)
    )

    db.add(message)
    await db.commit()
    await db.refresh(message)

    logger.info(f"Message sent | household_id={household_id} sender_id={sender_id}")

    return message

async def mark_message_read(
    db: AsyncSession,
    household_id: int,
    reader_id: int,
) -> None:
    """marks all unread messages not sent by the reader in one shot."""
    result = await db.execute(
        select(Message)
        .where(Message.household_id == household_id)
        .where(Message.sender_id != reader_id)
        .where(not Message.is_read)
    )
    
    messages = result.scalars().all()

    for message in messages:
        message.is_read = True


    await db.commit()
    logger.debug(f"Messages marked read | household_id={household_id} reader_id={reader_id}")

