# app/services/case_service.py
""""""

import logging
from datetime import datetime, timezone
from typing import List

from fastapi import HTTPException
from app.models import CaseStep, CaseVisibility, CaseType, CaseStepStatus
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
    case_type: CaseType = CaseType.MILESTONE,
) -> CaseStep:
    """Create and persist a new case step for a household.

    Args:
        db: Async database session.
        household_id: ID of the household this step belongs to.
        title: Short label for the step shown in the timeline.
        description: Longer explanation of what this step involves.
        step_date: Target or scheduled date for the step.
        order: Display order within the case timeline (ascending).
        is_complete: Whether the step is already marked done at creation.
        completed_at: Timestamp of completion; None if not yet complete.
        visibility: Who can see this step — client, lawyer, or both.
        type: Step category (e.g. MILESTONE, TASK).

    Returns:
        The newly created CaseStep with its database-assigned ID.
    """
    case_step = CaseStep(
        household_id = household_id,
        title = title,
        description = description,
        step_date = step_date,
        order = order,
        is_complete = is_complete,
        completed_at = completed_at,
        visibility = visibility,
        case_type = case_type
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
    """Fetch all case steps visible to the client for a household.

    Excludes any steps marked LAWYER_ONLY. Results are ordered by
    the step's display order field.

    Args:
        db: Async database session.
        household_id: ID of the household whose steps to retrieve.

    Returns:
        List of CaseStep records ordered by `order` ascending.
    """
    results = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.visibility != CaseVisibility.LAWYER_ONLY)
        .where(CaseStep.deleted_at == None)
        .order_by(CaseStep.order)
    )

    case_steps = results.scalars().all()

    logger.debug(f"Fetched case steps for client | household_id={household_id}")

    return case_steps

async def get_steps_for_lawyer(
    db: AsyncSession,
    household_id: int,
) -> List[CaseStep]:
    """Fetch all case steps visible to the lawyer for a household.

    Excludes any steps marked CLIENT_ONLY. Results are ordered by
    the step's display order field.

    Args:
        db: Async database session.
        household_id: ID of the household whose steps to retrieve.

    Returns:
        List of CaseStep records ordered by `order` ascending.
    """
    results = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.visibility != CaseVisibility.CLIENT_ONLY)
        .where(CaseStep.deleted_at == None)
        .order_by(CaseStep.order)
    )

    case_steps = results.scalars().all()

    logger.debug(f"Fetched case steps for lawyer | household_id={household_id}")

    return case_steps

async def update_case_step(
        db: AsyncSession,
        casestep_id: int,
        household_id: int,
        status: CaseStepStatus
) -> CaseStep:
    """Update the status of a case step, marking it complete if applicable.

    If `status` is COMPLETE, also sets `is_complete = True` and records
    the current UTC timestamp in `completed_at`.

    Args:
        db: Async database session.
        casestep_id: ID of the case step to update.
        household_id: Household ID used to scope the lookup (prevents
            cross-household access).
        status: The new status to apply to the step.

    Returns:
        The updated CaseStep after the commit.

    Raises:
        HTTPException: 404 if no matching step is found for the given
            household and step ID.
    """
    result = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.id == casestep_id)
        .where(CaseStep.deleted_at == None)
    )

    case_step = result.scalar_one_or_none()

    if not case_step:
        logger.warning(f"Case step not found. | household_id={household_id} casestep_id={casestep_id}")
        raise HTTPException(
            status_code=404,
            detail="Case not found."
        )

    case_step.status = status
    if status == CaseStepStatus.COMPLETE:
        case_step.is_complete = True
        case_step.completed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(case_step)

    logger.info(f"Case step updated | household_id={household_id} casestep_id={casestep_id}")
    return case_step

async def delete_case_step(
        db: AsyncSession,
        casestep_id: int,
        household_id: int,
) -> CaseStep:
    """Soft Delete a case step belonging to a household.

    Looks up the step by both `casestep_id` and `household_id` to prevent
    cross-household access before deletion. Want audit history on legal cases — knowing when a step was removed matters. Queiries will filter on `deleted_at`

    Args:
        db: Async database session.
        casestep_id: ID of the case step to delete.
        household_id: Household ID used to scope the lookup (prevents
            cross-household access).

    Returns:
        The CaseStep that was tagged soft delete.

    Raises:
        HTTPException: 404 if no matching step is found for the given
            household and step ID.
    """
    result = await db.execute(
        select(CaseStep)
        .where(CaseStep.household_id == household_id)
        .where(CaseStep.id == casestep_id)
        .where(CaseStep.deleted_at == None)
    )

    case_step = result.scalar_one_or_none()

    if not case_step:
        logger.warning(f"Case step not found. | household_id={household_id} casestep_id={casestep_id}")
        raise HTTPException(
            status_code=404,
            detail="Case not found."
        )

    
    case_step.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(case_step)

    logger.info(f"Case step deleted | household_id={household_id} casestep_id={casestep_id}")
    return case_step
