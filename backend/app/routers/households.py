import json
import logging
from datetime import date
from fastapi import APIRouter, BackgroundTasks, Depends, Form
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user, household_guard
from app.models.household import Household
from app.models.user import User
from app.services.event_service import on_appointment_confirmed
from app.services.case_service import get_steps_for_client
from app.services.message_service import get_unread_count


router = APIRouter(prefix="/household", tags=["household"], redirect_slashes=False)
logger = logging.getLogger(__name__)

# ============================================
# POST /household/appointment
# ============================================
@router.post("/appointment")
async def save_appointment(
    background_tasks: BackgroundTasks,
    appointment_date: str = Form(...),
    location: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Household).where(Household.id == current_user.household_id)
    )
    household = result.scalar_one()

    try:
        household.consulate_appointment_date = date.fromisoformat(appointment_date)
    except ValueError:
        household.consulate_appointment_date = None

    household.consulate_location = location.strip() or None
    await db.commit()

    background_tasks.add_task(
        on_appointment_confirmed,
        household_id=current_user.household_id,
        appointment_date=household.consulate_appointment_date,
        db=db
    )

    logger.info(
        f"Appointment saved | household_id={current_user.household_id} "
        f"date={household.consulate_appointment_date} location={household.consulate_location}"
    )

    # Tell HTMX to reload /summary into #doc-panel
    response = Response(status_code=204)
    response.headers["HX-Location"] = json.dumps({
        "path": "/summary",
        "target": "#doc-panel",
        "swap": "innerHTML",
    })
    return response

# ============================================
# GET /{id}/steps
# ============================================
@router.get("/{id}/steps")
async def get_case_steps(
    id: int,
    db: AsyncSession = Depends(get_db),
    household: Household = Depends(household_guard)
):
    case_steps = await get_steps_for_client(
        db,
        household_id=id
    )

    logger.debug(f"Case steps fetched | household_id={id}")
    
    return case_steps

# ====================================================
# GET /households/{household_id}/messages/unread-count
# ====================================================
@router.get("/{household_id}/messages/unread-count")
async def unread_count(
    household_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    household: Household = Depends(household_guard)
):
    count = await get_unread_count(db, household_id=household_id, reader_id=current_user.id)

    logger.debug(f"Unread count fetched | household_id={household_id} user_id={current_user.id} count={count}")

    return count