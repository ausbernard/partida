# app/services/message_service.py
"""Send and retrieve messages between lawyer and client."""

import logging
from datetime import datetime, timezone

from app.models import Message
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

async def get_messages_cursor(
    db: AsyncSession,
    household_id: int,
    cursor: int | None = None,  # message ID of the last message loaded
    limit: int = 30,             # Mobile-friendly batch size
) -> list[Message]:
    """
    Fetch messages using cursor-based pagination.
    Returns messages in DESC order (newest first, like WhatsApp).
    """

    # Base query
    query = select(Message).where(Message.household_id == household_id)

    if cursor:
        # Get the timestamp of the cursor message
        cursor_message = await db.get(Message, cursor)
        if cursor_message:
            query = query.where(Message.created_at < cursor_message.created_at)
    
    # Order by newest first, limit to page size + 1 to check for more
    query = query.order_by(Message.created_at.desc()).limit(limit + 1)
    
    results = await db.execute(query)
    messages = results.scalars().all()

    # Check if there are more messages to load
    has_more = len(messages) > limit
    if has_more:
        messages = messages[:-1]  # Remove the extra item
    
    # Next cursor is the ID of the last message in this batch
    next_cursor = messages[-1].id if messages and has_more else None
    
    return {
        "messages": messages,
        "next_cursor": next_cursor,
        "has_more": has_more,
    }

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
        .where(Message.is_read == False)
    )
    
    messages = result.scalars().all()

    for message in messages:
        message.is_read = True


    await db.commit()
    logger.debug(f"Messages marked read | household_id={household_id} reader_id={reader_id}")

async def get_unread_count(
    db: AsyncSession,
    household_id: int,
    reader_id: int,
) -> int:
    """marks all unread messages not sent by the reader in one shot."""
    result = await db.execute(
        select(func.count(Message.id))
        .where(Message.household_id == household_id)
        .where(Message.sender_id != reader_id)
        .where(Message.is_read == False)
    )
    
    count = result.scalar_one()         # No need to load all messages into memory just to count them.

    logger.debug(f"Unread message count fetched | household_id={household_id} reader_id={reader_id} count={count}")

    return count

