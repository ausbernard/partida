from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException
import logging

from app.models import Household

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