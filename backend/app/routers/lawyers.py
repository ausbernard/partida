import logging
from datetime import datetime
from fastapi import APIRouter, Depends, Form, Response

from app.database import get_db
from app.dependencies import require_lawyer
from app.models import User, CaseStep, CaseVisibility, CaseType, CaseStepStatus, HouseholdStatus
from app.services.lawyer_service import get_all_cases, get_case_by_id, update_case
from app.services.case_service import create_case_step, update_case_step, delete_case_step, get_steps_for_lawyer

from sqlalchemy.ext.asyncio import AsyncSession


router = APIRouter(prefix="/lawyer", tags=["lawyer"], redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# GET /lawyer/cases
# ============================================
@router.get("/cases")
async def list_cases(
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
):
    cases = await get_all_cases(db, lawyer.id)

    logger.debug(f"Cases fetched | lawyer_id={lawyer.id}")

    return [c.to_dict() for c in cases]

# ============================================
# GET /lawyer/cases/{id}
# ============================================
@router.get("/cases/{id}")
async def get_case(
    id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
):
    case = await get_case_by_id(db, lawyer.id, id)
    
    logger.debug(f"Cases fetched | lawyer_id={lawyer.id}")

    return case.to_dict()

# ============================================
# PATCH /lawyer/cases/{id}
# ============================================
@router.patch("/cases/{id}")
async def case_update(
    id: int,
    lawyer_status: HouseholdStatus = Form(...),
    lawyer_deadline: datetime | None = Form(None),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
):
    case = await update_case(db, lawyer.id, id, lawyer_status, lawyer_deadline)
    
    logger.info(f"Case updated | household_id={id} lawyer_id={lawyer.id}")

    return case.to_dict()

# ============================================
# GET /cases/{id}/steps
# ============================================
@router.get("/cases/{id}/steps")
async def get_case_steps(
    id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
):
    case_steps = await get_steps_for_lawyer(
        db,
        household_id=id
    )

    logger.debug(f"Case Steps | household_id={id} lawyer_id={lawyer.id}")

    return [c.to_dict() for c in case_steps]


# ============================================
# POST /lawyer/cases/{id}/steps
# ============================================
@router.post("/cases/{id}/steps")
async def create_step(
    id: int,
    step_date: datetime = Form(...),
    order: int = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    visibility: CaseVisibility = Form(CaseVisibility.CLIENT_AND_LAWYER),
    case_type: CaseType = Form(CaseType.MILESTONE),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
) -> CaseStep:
    
    case_step = await create_case_step(
        db,
        household_id=id,
        title=title,
        description=description,
        step_date=step_date,
        order=order,
        visibility=visibility,
        case_type=case_type,
    )

    logger.info(f"Case step created | case_step_id={case_step.id} household_id={id} lawyer_id={lawyer.id}")

    return case_step.to_dict()

# ============================================
# PATCH /lawyer/cases/{id}/steps/{step_id}
# ============================================
@router.patch("/cases/{id}/steps/{step_id}")
async def update_step(
    id: int,
    step_id: int,
    status: CaseStepStatus = Form(...),
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
) -> CaseStep:
    
    case_step = await update_case_step(
        db,
        household_id=id,
        casestep_id=step_id,
        status=status
    )

    logger.info(f"Case step updated | case_step_id={case_step.id} household_id={id} lawyer_id={lawyer.id}")

    return case_step.to_dict()

# ============================================
# DELETE /lawyer/cases/{id}/steps/{step_id}
# ============================================
@router.delete("/cases/{id}/steps/{step_id}")
async def delete_step(
    id: int,
    step_id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
) -> CaseStep:
    
    case_step = await delete_case_step(
        db,
        household_id=id,
        casestep_id=step_id,
    )

    logger.info(f"Case step soft deleted | case_step_id={case_step.id} household_id={id} lawyer_id={lawyer.id}")

    return case_step.to_dict()