# app/services/member_service.py
import logging

from app.models import Member, MemberPermission, MemberStatus
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# ============================================
# ADMIN QUORUM CHECK (shared validator)
# ============================================
"""Count active admins in household
- Used by both update permission and remove member
- Lives here, not in the router
"""
async def count_active_admins(db: AsyncSession, household_id: int) -> int:
    result = await db.execute(
        select(Member).where(
            Member.household_id == household_id,
            Member.permission == MemberPermission.ADMIN,
            Member.status == MemberStatus.ACTIVE
        )
    )
    
    admins = result.scalars().all()
    
    return len(admins)

# ============================================
# GET HOUSEHOLD MEMBERS
# ============================================
async def get_all_household_members(
    db: AsyncSession,
    household_id: int
) -> list[Member]:
    result = await db.execute(
        select(Member).where(
            Member.household_id == household_id,
            Member.status != MemberStatus.REMOVED
        ).order_by(Member.role, Member.permission, Member.created_at)
    )
    
    members = result.scalars().all()
    logger.debug(f"Found {len(members)} members for household_id={household_id}")
    return members


# ============================================
# GET MEMBER BY ID
# ============================================
async def get_member_by_id(
    db: AsyncSession,
    member_id: int, 
    household_id: int
) -> Member:
    result = await db.execute(
        select(Member).where(
            Member.id == member_id,
            Member.household_id == household_id
        )
    )
    
    member = result.scalar_one_or_none()
    
    if not member:
        logger.warning(f"Member {member_id} not found in household {household_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Member not found"
        )
    
    return member

# ============================================
# UPDATE MEMBER PERMISSION
# ============================================
"""Change admin/viewer permission for a member

Guards:
- Only admins can change permissions
- Last active admin cannot step down
- Pending invites don't count toward admin quorum
"""
async def update_member_permission(
    db: AsyncSession,
    member_id: int,
    household_id: int,
    new_permission: MemberPermission,
    requesting_member: Member
) -> Member:
    # guard 1: only admins can change permissions
    if requesting_member.permission != MemberPermission.ADMIN:
        logger.warning(f"Member {requesting_member.id} attempted to change permissions without admin rights")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can change permissions"
        )
    
    member = await get_member_by_id(db, member_id, household_id)
    
    # guard 2: last active admin cannot step down
    if (
        member.permission == MemberPermission.ADMIN and new_permission == MemberPermission.VIEWER
    ):
        active_admins = await count_active_admins(db, household_id)
        if active_admins <= 1:
            logger.warning(f"Member {member_id} is the last active admin in household {household_id} and cannot step down")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot change permission: household must have at least one active admin"
            )
    
    member.permission = new_permission
    await db.commit()
    await db.refresh(member)
    
    logger.info(f"Permission updated | member_id={member_id} new_permission={new_permission}")
    
    return member

# ============================================
# REMOVE MEMBER
# ============================================
"""Soft remove user: Set member status to "removed"
Guards:
- Cannot remove last active admin
- Only admins can remove members
"""

async def remove_member(
    db: AsyncSession,
    member_id: int,
    household_id: int,
    requesting_member: Member
) -> Member:
    
    # guard 1: only admins can change permissions
    if requesting_member.permission != MemberPermission.ADMIN:
        logger.warning(f"Member {requesting_member.id} attempted to remove member {member_id} without admin rights")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can remove members"
        )
    
    member = await get_member_by_id(db, member_id, household_id)
    
    # guard 2: cannot remove last active admin
    if member.permission ==  MemberPermission.ADMIN:
         active_admins = await count_active_admins(db, household_id)
         if active_admins <= 1:
             logger.warning(f"Member {member_id} is the last active admin in household {household_id} and cannot step down")
             raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot change permission: household must have at least one active admin"
            )
    
    member.status = MemberStatus.REMOVED
    await db.commit()
    await db.refresh(member)
    
    logger.info(f"Member removed | member_id={member_id} household_id={household_id}")
    
    return member

