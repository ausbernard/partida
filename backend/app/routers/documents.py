
import logging

from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models import Member, MemberPermission, User
from app.services.document_service import (
    get_member_documents,
    update_document_metadata,
    update_document_status,
)
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi import status as http_status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/documents", tags=["document"], redirect_slashes=False)
logger = logging.getLogger(__name__)


# ============================================
# REQUEST SCHEMA
# ============================================
class UpdateMetadataRequest(BaseModel):
    family_member_id: int
    metadata: dict

# ============================================
# GET /documents/{member_id}
# ============================================
@router.get("/member/{member_id}", response_model=None)
async def get_documents(
    member_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    ### Get all documents for a member

    Returns personal and family documents for a member.

    **Guards:**
    - Must be authenticated + onboarded
    - Member must belong to current user's household
    """
    
    docs = await get_member_documents(
        db = db,
        member_id=member_id,
        household_id=current_user.household_id
    )
    
    return docs

# ============================================
# PATCH /documents/{document_id}/status
# ============================================
@router.patch("/{document_id}/status")
async def update_status(
    request: Request,
    document_id: int,
    status: str = Form(...),
    family_member_id: int = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Check if user is updating their own document
    if family_member_id != current_user.member_id:
        # User is trying to update someone else's document
        # Need to check if they're an admin - fetch member record
        current_member = await db.execute(
            select(Member).where(Member.id == current_user.member_id)
        )
        current_member = current_member.scalar_one_or_none()
        
        # ADD THIS DEBUG LINE
        logger.info(
            f"🔍 Permission check | "
            f"member_id={current_user.member_id} | "
            f"name={current_member.name if current_member else 'unknown'} | "
            f"role={current_member.role.value if current_member else 'unknown'} | "
            f"permission={current_member.permission.value if current_member else 'unknown'} | "
            f"effective_permission={current_member.effective_permission if current_member else 'unknown'}"
        )
        
        if not current_member or current_member.effective_permission != MemberPermission.ADMIN.value:
            logger.warning(
                f"🚫 Unauthorized update attempt | "
                f"user_member_id={current_user.member_id} | "
                f"user_name={current_member.name if current_member else 'unknown'} | "
                f"user_permission={current_member.permission.value if current_member else 'unknown'} | "
                f"effective_permission={current_member.effective_permission if current_member else 'unknown'} | "
                f"target_member_id={family_member_id} | "
                f"document_id={document_id} | "
                f"status={status}"
            )
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Only household administrators can update documents for other members"
            )
        
        logger.info(
            f"✅ Admin update | "
            f"admin_member_id={current_user.member_id} | "
            f"admin_name={current_member.name} | "
            f"target_member_id={family_member_id} | "
            f"document_id={document_id} | "
            f"new_status={status}"
        )
    else:
        logger.info(
            f"✅ Self update | "
            f"member_id={current_user.member_id} | "
            f"document_id={document_id} | "
            f"new_status={status}"
        )
    
    await update_document_status(
        db=db,
        document_id=document_id,
        member_id=family_member_id,
        household_id=current_user.household_id,
        new_status=status
    )
    
    return templates.TemplateResponse(
        request,
        "fragments/status_badge_fragment.html",
        {
            **base_context(request),
            "document_id": document_id,
            "family_member_id": family_member_id,
            "status": status,
            "tooltip": "",
        }
    )


# ============================================
# PATCH /documents/{document_id}/metatdata
# ============================================
@router.patch("/{document_id}/metadata")
async def update_metadata(
    request: Request,
    document_id: int,
    body: UpdateMetadataRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Check if user is updating their own document
    if body.family_member_id != current_user.member_id:
        # User is trying to update someone else's document
        # Need to check if they're an admin - fetch member record
        current_member = await db.execute(
            select(Member).where(Member.id == current_user.member_id)
        )
        current_member = current_member.scalar_one_or_none()
    
        # ADD THIS DEBUG LINE
        logger.info(
            f"🔍 Permission check | "
            f"member_id={current_user.member_id} | "
            f"name={current_member.name if current_member else 'unknown'} | "
            f"role={current_member.role.value if current_member else 'unknown'} | "
            f"permission={current_member.permission.value if current_member else 'unknown'} | "
            f"effective_permission={current_member.effective_permission if current_member else 'unknown'}"
        )
        
        if not current_member or current_member.effective_permission != MemberPermission.ADMIN.value:
            logger.warning(
                f"🚫 Unauthorized update attempt | "
                f"user_member_id={current_user.member_id} | "
                f"user_name={current_member.name if current_member else 'unknown'} | "
                f"user_permission={current_member.permission.value if current_member else 'unknown'} | "
                f"effective_permission={current_member.effective_permission if current_member else 'unknown'} | "
                f"target_member_id={body.family_member_id} | "
                f"document_id={document_id} | "
                f"metadata_json={body.metadata}"
            )
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Only household administrators can update documents for other members"
            )
        
        logger.info(
            f"✅ Admin update | "
            f"admin_member_id={current_user.member_id} | "
            f"admin_name={current_member.name} | "
            f"target_member_id={body.family_member_id} | "
            f"document_id={document_id} | "
            f"metadata_json={body.metadata}"
        )
    else:
        logger.info(
            f"✅ Self update | "
            f"member_id={current_user.member_id} | "
            f"document_id={document_id} | "
            f"metadata_json={body.metadata}"
        )
    
    result = await update_document_metadata(
        db=db,
        document_id=document_id,
        member_id=body.family_member_id,
        household_id=current_user.household_id,
        metadata=body.metadata
    )
    
    return result