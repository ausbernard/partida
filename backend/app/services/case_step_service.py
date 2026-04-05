# app/services/case_step_service.py
""""""

import logging
from datetime import datetime, timezone

from app.models import CaseStep, CaseVisibility, CaseType
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

async def create_case_step(
    db: AsyncSession,
    household_id: int,
    title: str,
    description: str,
    step_date: datetime,
    order: int,
    is_complete: bool = False,
    completed_at: datetime | None = None,
    visibility: CaseVisibility = CaseVisibility.CLIENT_AND_LAWYER,
    type: CaseType = CaseType.MILESTONE,
) -> CaseStep:
    
    case_step = CaseStep(
        household_id = household_id,
        title = title,
        description = description,
        step_date = step_date,
        order = order,
        is_complete = is_complete,
        completed_at = completed_at,
        visibility = visibility,
        type = type
    )

    db.add(case_step)
    await db.commit()
    await db.refresh(case_step)

    logger.info(f"Case step created | case_step_id={case_step.id} household_id={household_id} title={title}")

    return case_step


async def get_steps_for_client(
    db: AsyncSession,
    household_id: int,
) -> List[CaseStep]:
    
    results = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.visibility != CaseVisibility.LAWYER_ONLY)
        .order_by(CaseStep.order)
    )

    case_steps = results.scalars().all()

    logger.info(f"Fetched case steps for client | household_id={household_id}")

    return case_steps

async def get_steps_for_lawyer(
    db: AsyncSession,
    household_id: int,
) -> List[CaseStep]:
    
    results = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.visibility != CaseVisibility.CLIENT_ONLY)
        .order_by(CaseStep.order)
    )

    case_steps = results.scalars().all()

    logger.info(f"Fetched case steps for lawyer | household_id={household_id}")

    return case_steps

async def get_steps_for_client_and_lawyer(
    db: AsyncSession,
    household_id: int,
) -> List[CaseStep]:
    
    results = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.visibility == CaseVisibility.CLIENT_AND_LAWYER)
        .order_by(CaseStep.order)
    )

    case_steps = results.scalars().all()

    logger.info(f"Fetched case steps for client and lawyer | household_id={household_id}")

    return case_steps