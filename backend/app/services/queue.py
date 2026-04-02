# app/services/queue.py
import logging
from dataclasses import dataclass
from datetime import date
from enum import Enum as PythonEnum

from app.models.document import DocumentStatus, FamilyDocument, PersonalDocument
from app.services.document_service import _TITLE_TO_DOC_KEY, verify_member_in_household
from app.services.timing import check_document_timing
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class Priority(PythonEnum):
    URGENT = "URGENT"        # has lead time, start_by passed or within 7 days
    HIGH = "HIGH"           # has lead time, start_by 8-30 days away
    MEDIUM = "MEDIUM"       # no lead time, not started
    LOW = "LOW"             # no lead time, in progress

@dataclass
class QueueItem:
    document_id: int
    doc_key: str
    title: str
    member_id: int | None   # None for shared/family docs
    priority: Priority
    start_by: date | None
    days_remaining: int | None
    is_shared: bool
    status: str = "not_started"

logger = logging.getLogger(__name__)


def score_document(
        doc_key: str,
        status: str,  
        anchor_date: date,
) -> Priority:
    timing = check_document_timing(
        doc_key=doc_key,
        anchor_date=anchor_date
    )

    if not timing.start_by:
        # no lead time
        if status == 'in_progress':
            priority = Priority.LOW
        else:
            priority = Priority.MEDIUM
    
    else:
        if status == "in_progress":
            priority = Priority.HIGH  # already started — keep visible in DO NOW regardless of timing
        else:
            days_until_start = (timing.start_by - date.today()).days
            if days_until_start <= 7:
                priority = Priority.URGENT
            elif days_until_start <= 30:
                priority = Priority.HIGH
            else:
                priority = Priority.MEDIUM
    
    return priority

async def build_member_queue(
        db: AsyncSession,
        member_id: int,
        household_id: int,
        anchor_date: date,
) -> list[QueueItem]:
    await verify_member_in_household(db, member_id, household_id)
    
    # find the document - personal first, then family
    personal = await db.execute(
        select(PersonalDocument).where(
            PersonalDocument.member_id == member_id,
            PersonalDocument.status != DocumentStatus.FINISHED
        )
    )
    
    personal_docs = personal.scalars().all()
    
    family = await db.execute(
        select(FamilyDocument).where(
            FamilyDocument.member_ids.contains([member_id]),
            FamilyDocument.status != DocumentStatus.FINISHED
        )
    )

    family_docs = family.scalars().all()
    
    queue = []
    
    for doc in personal_docs:
        doc_key = doc.doc_key or _TITLE_TO_DOC_KEY.get(doc.title, "")
        timing = check_document_timing(doc_key=doc_key, anchor_date=anchor_date)
        priority = score_document(doc_key, doc.status.value, anchor_date)
        queue.append(QueueItem(
            document_id=doc.id,
            doc_key=doc_key,
            title=doc.title,
            member_id=doc.member_id,
            priority=priority,
            start_by=timing.start_by,
            days_remaining=timing.days_remaining,
            is_shared=False,
            status=doc.status.value,
        ))

    for doc in family_docs:
        doc_key = doc.doc_key or _TITLE_TO_DOC_KEY.get(doc.title, "")
        timing = check_document_timing(doc_key=doc_key, anchor_date=anchor_date)
        priority = score_document(doc_key, doc.status.value, anchor_date)
        queue.append(QueueItem(
            document_id=doc.id,
            doc_key=doc_key,
            title=doc.title,
            member_id=None,
            priority=priority,
            start_by=timing.start_by,
            days_remaining=timing.days_remaining,
            is_shared=True,
            status=doc.status.value,
        ))
    
    # sort by priority
    priority_order = [Priority.URGENT, Priority.HIGH, Priority.MEDIUM, Priority.LOW]
    queue.sort(key=lambda item: priority_order.index(item.priority))

    return queue