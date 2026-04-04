import logging

from app.database import get_db
from app.dependencies import require_lawyer
from app.models import User
from app.services.lawyer_service import get_all_cases, get_case_by_id
from fastapi import APIRouter, Depends, Form, Response
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/lawyer", tags=["lawyer"], redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# GET /cases
# ============================================
@router.get("/cases")
async def get_cases(
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
):
    cases = await get_all_cases(db, lawyer.id)

    logger.debug(f"Cases fetched | lawyer_id={lawyer.id}")

    return [c.to_dict() for c in cases]

# ============================================
# GET /cases/{id}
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
# PATCH /cases/{id}
# ============================================
