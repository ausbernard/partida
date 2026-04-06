import logging

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.models.user import PlatformRole, UserPermission
from app.services.invite_service import accept_invite, create_invite
from app.services.email_service import send_invite_email
from fastapi import APIRouter, Depends, Form, HTTPException, Response, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/invites", tags=["invites"], redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# POST /invites
# ============================================
@router.post("/")
async def invite(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    email: str = Form(...)
):
    # verify current_user.platform_role == "lawyer" or "admin" → 403
    if current_user.platform_role not in (PlatformRole.LAWYER, PlatformRole.ADMIN):
        raise HTTPException(
            status_code=403, 
            detail=f"User not authorized | user_id={current_user.id} "
        )
    
    invite, token = await create_invite(
        db,
        household_id=current_user.household_id,
        invited_by=current_user.id,
        email= email
    )

    background_tasks.add_task(
        send_invite_email,
        to_email=email,
        token=token,
        invited_by_name=current_user.full_name,  
        )
 
    return Response(status_code=201)

    
# ============================================
# GET /invites/{token}
# ============================================
@router.get("/{token}")
async def redeem_invite(
    token: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # accept_invite(db, token, current_user.id)
    await accept_invite(db, token, current_user.id)
    
    logger.info(f"Invite redeemed | token={token} user_id={current_user.id}")
 
    return Response(status_code=200)