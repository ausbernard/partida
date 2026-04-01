# app/routers/members.py
import logging

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Member, User
from app.schemas.member import UpdateMemberPermission
from app.services.member_service import (
    get_all_household_members,
    get_member_by_id,
    remove_member,
)
from app.services.member_service import (
    update_member_permission as svc_update_member_permission,
)
from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/members", tags=["members"], redirect_slashes=False)
logger = logging.getLogger(__name__)

# ============================================
# GET /members
# ============================================
@router.get("/")
async def get_members(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> list:
    """Get all members in the current user's household
    Returns all active members in the current user's household.

    **Guards:**
    - Must be authenticated
    - Must have completed onboarding
    """
    members = await get_all_household_members(db, current_user.household_id)
    
    return [m.to_dict() for m in members]
        
# ============================================
# GET /members/{member_id}
# ============================================ 
@router.get("/{member_id}", response_model=None)
async def get_member(
    member_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Member:
    """
    ### Get a single member by id

    Verifies the member belongs to the current user's household.
    Returns 403 if member not found — does not leak existence.
    """
    member = await get_member_by_id(db, member_id, current_user.household_id)
    
    return member.to_dict()

# ============================================
# PUT /members/{member_id}/name
# ============================================
@router.put("/{member_id}/name", response_model=None)
async def update_member_name(
    member_id: int,
    name: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a member's display name. Admin only."""
    requesting_member = await get_member_by_id(db, current_user.member_id, current_user.household_id)
    if requesting_member.effective_permission != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    target = await get_member_by_id(db, member_id, current_user.household_id)
    target.name = name.strip()
    await db.commit()
    await db.refresh(target)

    logger.info(f"Member name updated | member_id={member_id} name={target.name}")
    return target.to_dict()


# ============================================
# PATCH /members/{member_id}/permission
# ============================================
@router.patch("/{member_id}/permission", response_model=None)
async def update_member_permission(
    member_id: int,
    payload: UpdateMemberPermission,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Member:
    """
    ### Update a member's permission

    **Guards:**
    - Must be authenticated + onboarded
    - Only admins can change permissions
    - Last active admin cannot step down
    - Pending invites don't count toward admin quorum
    """
    requesting_member = await get_member_by_id(db, member_id, current_user.household_id)

    updated_member = await svc_update_member_permission(
        db=db,
        member_id = requesting_member.id,
        household_id = requesting_member.household_id,
        new_permission = payload.permission,
        requesting_member = requesting_member
    )
    
    return updated_member.to_dict()

# ============================================
# DELETE /members/{member_id}
# ============================================
@router.delete("/{member_id}", response_model=None)
async def delete_member(
    member_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    ### Remove a member from the household

    Soft delete — sets member status to removed.

    **Guards:**
    - Must be authenticated + onboarded
    - Only admins can remove members
    - Cannot remove last active admin
    """
    requesting_member = await get_member_by_id(db, current_user.member_id, current_user.household_id)
    
    removed_member = await remove_member(db, member_id=member_id, household_id=current_user.household_id, requesting_member=requesting_member)
    
    return removed_member.to_dict()