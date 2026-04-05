from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException
import logging
from datetime import datetime

from app.models import Household, HouseholdStatus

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