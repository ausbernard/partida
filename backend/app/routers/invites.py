import logging

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.models.user import PlatformRole, UserPermission
from app.services.invite_service import accept_invite, create_invite
from fastapi import APIRouter, Depends, Form, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/invites", tags=["invites"], redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# POST /invites
# ============================================
@router.post("/")
async def invite(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    email: str = Form(...),
    # background_tasks: BackgroundTasks
):
    # verify current_user.platform_role == "lawyer" or "admin" → 403
    if current_user.platform_role not in (PlatformRole.LAWYER):
        raise HTTPException(
            status_code=403, 
            detail=f"User {current_user.id} not a lawyer"
        )
    
    if current_user.platform_role != UserPermission.ADMIN:
        raise HTTPException(
            status_code=403, 
            detail=f"User {current_user.id} not an admin"
        )
    
    invite, token = await create_invite(
        db,
        household_id=current_user.household_id,
        invited_by=current_user.id,
        email= email
    )

    # TODO: background_tasks.add_task(send_invite_email, email=email, token=token)

    logger.info(f"Invite created | invite_id={invite.id} household_id={current_user.household_id} | email={email} invited_by={current_user.id}")
 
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