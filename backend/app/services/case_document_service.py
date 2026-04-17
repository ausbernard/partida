import logging
from datetime import date, datetime, timezone

from app.models.case_document import CaseDocument
from app.models.document import DocumentStatus
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def get_case_documents(
    db: AsyncSession,
    household_id: int,
) -> list[CaseDocument]:
    result = await db.execute(
        select(CaseDocument)
        .where(CaseDocument.household_id == household_id)
        .where(CaseDocument.deleted_at == None)  # noqa: E711
        .order_by(CaseDocument.order, CaseDocument.created_at)
    )
    return result.scalars().all()


async def create_case_document(
    db: AsyncSession,
    household_id: int,
    document_name: str,
    status: DocumentStatus = DocumentStatus.NOT_STARTED,
    due_date: date | None = None,
    expiry_date: date | None = None,
    notes: str | None = None,
) -> CaseDocument:
    doc = CaseDocument(
        household_id=household_id,
        document_name=document_name,
        status=status,
        due_date=due_date,
        expiry_date=expiry_date,
        notes=notes,
        is_custom=True,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    logger.info(f"Case document created | id={doc.id} household_id={household_id}")
    return doc


async def get_published_documents(
    db: AsyncSession,
    household_id: int,
) -> list[CaseDocument]:
    result = await db.execute(
        select(CaseDocument)
        .where(CaseDocument.household_id == household_id)
        .where(CaseDocument.deleted_at == None)  # noqa: E711
        .where(CaseDocument.is_published == True)  # noqa: E712
        .order_by(CaseDocument.order, CaseDocument.created_at)
    )
    return result.scalars().all()


async def update_case_document(
    db: AsyncSession,
    doc_id: int,
    household_id: int,
    status: DocumentStatus | None = None,
    document_name: str | None = None,
    due_date: date | None = None,
    expiry_date: date | None = None,
    notes: str | None = None,
    is_published: bool | None = None,
) -> CaseDocument:
    result = await db.execute(
        select(CaseDocument)
        .where(CaseDocument.id == doc_id)
        .where(CaseDocument.household_id == household_id)
        .where(CaseDocument.deleted_at == None)  # noqa: E711
    )
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    if status is not None:
        doc.status = status
    if document_name is not None:
        doc.document_name = document_name
    if due_date is not None:
        doc.due_date = due_date
    if expiry_date is not None:
        doc.expiry_date = expiry_date
    if notes is not None:
        doc.notes = notes
    if is_published is not None:
        doc.is_published = is_published

    await db.commit()
    await db.refresh(doc)
    logger.info(f"Case document updated | id={doc_id} household_id={household_id}")
    return doc


async def delete_case_document(
    db: AsyncSession,
    doc_id: int,
    household_id: int,
) -> None:
    result = await db.execute(
        select(CaseDocument)
        .where(CaseDocument.id == doc_id)
        .where(CaseDocument.household_id == household_id)
        .where(CaseDocument.deleted_at == None)  # noqa: E711
    )
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    doc.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    logger.info(f"Case document deleted | id={doc_id} household_id={household_id}")
