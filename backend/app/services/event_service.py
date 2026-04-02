import logging
from datetime import date

from app.models import DocumentStatus, FamilyDocument, PersonalDocument
from app.services.member_service import get_all_household_members
from app.services.queue import Priority, score_document
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

async def on_appointment_confirmed(
    household_id: int,
    appointment_date: date,
    db: AsyncSession
) -> None:
    # needed as a check to be able to get all household members
    members = await get_all_household_members(db, household_id)
    member_ids = [m.id for m in members]

    # one query for all personal docs
    personal_result = await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id.in_(member_ids),
                PersonalDocument.status != DocumentStatus.FINISHED
            )
    )
    
    personal_docs = personal_result.scalars().all()

    # one query for all family docs
    family_result = await db.execute(
        select(FamilyDocument).where(
            FamilyDocument.household_id == household_id,
            FamilyDocument.status != DocumentStatus.FINISHED
        )
    )
    family_docs = family_result.scalars().all()

    for doc in personal_docs + family_docs:
        doc_key = doc.doc_key or ""
        priority = score_document(doc_key, doc.status.value, appointment_date)
        if priority in (Priority.URGENT, Priority.HIGH):
            logger.warning(
                f"doc after appointment set | "
                f"doc_key={doc_key} priority={priority.value}"
            )

