import logging
from datetime import datetime

from app.models import CaseStep, Household, HouseholdStatus, Member
from app.services.message_service import get_messages_cursor
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

async def get_all_cases(
    db: AsyncSession,
    lawyer_id: int,
) -> list[Household]:
    result = await db.execute(
        select(Household).where(Household.lawyer_id == lawyer_id)
    )
    cases = result.scalars().all()

    logger.debug(f"Cases fetched | lawyer_id={lawyer_id} count={len(cases)}")

    return cases

async def get_case_by_id(
    db: AsyncSession,
    lawyer_id: int,
    id: int,
) -> Household:
    result = await db.execute(
        select(Household)
        .where(Household.lawyer_id == lawyer_id)
        .where(Household.id == id)
    )
    case = result.scalar_one_or_none()

    if not case:
        logger.warning(f"Case not found. | lawyer_id={lawyer_id}, id={id}")
        raise HTTPException(
            status_code=404, 
            detail="Case not found."
        )

    logger.debug(f"Cases fetched | lawyer_id={lawyer_id} id={id}")
    
    return case

async def update_case(
        db: AsyncSession,
        lawyer_id: int,
        household_id: int,
        status: HouseholdStatus,
        lawyer_deadline: datetime | None = None
) -> Household:
    """"""
    result = await db.execute(
        select(Household)
        .where(Household.lawyer_id == lawyer_id)
        .where(Household.id == household_id)
    )

    case = result.scalar_one_or_none()

    if not case:
        logger.warning(f"Case not found. | household_id={household_id}")
        raise HTTPException(
            status_code=404,
            detail="Case not found."
        )

    case.case_status = status
    case.lawyer_deadline = lawyer_deadline

    await db.commit()
    await db.refresh(case)

    logger.info(f"Case updated | household_id={household_id} case_status={status}")
    return case


async def get_case_detail(
    db: AsyncSession,
    household_id: int,
    lawyer_id: int,
) -> dict | None:
    
    household_result = await db.execute(
        select(Household)
        .where(Household.id == household_id)
        .where(Household.lawyer_id == lawyer_id)
    )
    household = household_result.scalar_one_or_none()

    if not household:
        logger.warning(f"Case not found | household_id={household_id} lawyer_id={lawyer_id}")
        return None

    members_result = await db.execute(
        select(Member).where(Member.household_id == household_id)
    )
    members = members_result.scalars().all()

    messages_result = await get_messages_cursor(db, household_id)
    messages = messages_result["messages"]

    steps_result = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.deleted_at == None)
        .order_by(CaseStep.order)
    )
    steps = steps_result.scalars().all()

    logger.debug(f"Case detail fetched | household_id={household_id} lawyer_id={lawyer_id}")

    return {
        "household": household.to_dict(),
        "members": [m.to_dict() for m in members],
        "messages": [m.to_dict() for m in messages],
        "steps": [s.to_dict() for s in steps],
    }