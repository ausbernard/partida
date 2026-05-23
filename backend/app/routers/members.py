# app/routers/members.py
import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Member, User
from app.models.invite import HouseholdInvite
from app.models.member import MemberRole, MemberPermission, MemberStatus
from app.schemas.member import UpdateMemberPermission
from app.services.email_service import send_invite_email
from app.services.document_service import seed_single_member_documents
from app.services.member_service import (
    get_all_household_members,
    get_member_by_id,
    remove_member,
)
from app.services.member_service import (
    update_member_permission as svc_update_member_permission,
)
from fastapi import APIRouter, Depends, Form, HTTPException, Request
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
# POST /members — add a new household member
# ============================================
@router.post("/", response_model=None)
async def add_member(
    request: Request,
    name: str = Form(...),
    role: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    requesting_member = await get_member_by_id(db, current_user.member_id, current_user.household_id)
    if requesting_member.effective_permission != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    role_enum = MemberRole.CHILD if role == "child" else MemberRole.ADULT

    member = Member(
        household_id=current_user.household_id,
        name=name.strip(),
        role=role_enum,
        permission=MemberPermission.VIEWER,
        status=MemberStatus.ACTIVE,
    )
    db.add(member)
    await db.flush()

    await seed_single_member_documents(
        db=db,
        member_id=member.id,
        role=role,
        household_id=current_user.household_id,
    )
    await db.commit()

    logger.info(f"Member added | member_id={member.id} name={member.name} role={role} household_id={current_user.household_id}")

    from app.dependencies import base_context, templates
    from app.routers.settings import _settings_context
    ctx = await _settings_context(db, current_user)
    return templates.TemplateResponse(
        request,
        "fragments/settings.html",
        {**base_context(request), **ctx},
    )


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


# ============================================
# POST /members/{member_id}/resend-invite
# ============================================
@router.post("/{member_id}/resend-invite")
async def resend_member_invite(
    member_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Admin resends (or creates) an invite for a pending member."""
    requesting_member = await get_member_by_id(db, current_user.member_id, current_user.household_id)
    if requesting_member.effective_permission != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    target = await get_member_by_id(db, member_id, current_user.household_id)
    if target.household_id != current_user.household_id:
        raise HTTPException(status_code=403, detail="Member not in your household")

    # Find existing non-accepted invite, or create one
    result = await db.execute(
        select(HouseholdInvite).where(
            HouseholdInvite.household_id == current_user.household_id,
            HouseholdInvite.member_id == member_id,
            HouseholdInvite.accepted == False,
        )
    )
    invite = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if invite:
        invite.token = secrets.token_urlsafe(32)
        invite.expires_at = now + timedelta(days=3)
    else:
        invite = HouseholdInvite(
            household_id=current_user.household_id,
            member_id=member_id,
            email=None,
            token=secrets.token_urlsafe(32),
            expires_at=now + timedelta(days=3),
        )
        db.add(invite)

    await db.commit()
    await db.refresh(invite)

    if invite.email:
        await send_invite_email(
            to_email=invite.email,
            token=invite.token,
            invited_by_name=current_user.full_name or current_user.email,
        )

    logger.info(f"Member invite resent | member_id={member_id} invite_id={invite.id} by=user_id={current_user.id}")
    invite_link = str(request.base_url) + f"invites/{invite.token}"
    return {"status": "ok", "token": invite.token, "link": invite_link}