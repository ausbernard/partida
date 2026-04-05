import logging

from app.database import get_db
from app.dependencies import require_lawyer
from app.models import User
from app.services.lawyer_service import get_all_cases, get_case_by_id
from fastapi import APIRouter, Depends, Form, Response
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
router = APIRouter(redirect_slashes=False)

# ============================================
# REQUEST SCHEMA
# ============================================

# ============================================
# POST /lawyer/cases/{id}/steps
# ============================================
@router.post("/lawyer/cases/{id}/steps")
async def get_lawyer_cases_steps(
    id: int,
    db: AsyncSession = Depends(get_db),
    lawyer: User = Depends(require_lawyer)
)