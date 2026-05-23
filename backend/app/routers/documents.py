
import logging
from typing import List

from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models import Household, Member, MemberPermission, User
from app.models.document import PersonalDocument
from app.services.document_service import (
    create_custom_document,
    delete_custom_document,
    get_document_by_id,
    get_member_documents,
    update_document_metadata,
    update_document_status,
)
from app.services.member_service import get_all_household_members
from app.services.timing import check_document_timing
from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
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
# GET /documents/{document_id}/detail
# ============================================
@router.get("/{document_id}/detail")
async def get_document_detail(
    request: Request,
    document_id: int,
    member_id: int,             # member_id as a query param — the frontend passes it to know whose perspective we're viewing the doc from.
    is_family: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get document detail for a specific document. Used for the document detail drawer on the frontend."""
    doc = await get_document_by_id(db, document_id, current_user.household_id, member_id, prefer_family=(is_family == "1"))

    anchor_date = None

    # Fetch household to get anchor date
    result = await db.execute(
        select(Household).where(Household.id == current_user.household_id)
    )
    household = result.scalar_one()

    if household.consulate_appointment_date:
        anchor_date = household.consulate_appointment_date
    elif household.target_move_date:
        anchor_date = household.target_move_date
    
    # Fetch document timing information
    timing = None

    if doc["doc_key"] and anchor_date:
        timing = check_document_timing(doc["doc_key"], anchor_date)

    # Fetch household members
    household_members = await get_all_household_members(db, household.id)

    metadata = doc.get("metadata_json") or {}
    # For custom docs, merge dedicated columns into metadata on first load
    if doc.get("is_custom"):
        if doc.get("notes") and not metadata.get("notes"):
            metadata = {**metadata, "notes": doc["notes"]}
        if doc.get("link_url") and not metadata.get("link_url"):
            metadata = {**metadata, "link_url": doc["link_url"]}

    return templates.TemplateResponse(
        request,
        "fragments/doc_detail.html",
        {
            **base_context(request),
            "doc": doc,
            "timing": timing,
            "members": household_members,
            "metadata": metadata,
            "document_type": doc.get("document_type"),
        }
    )

    

# ============================================
# PATCH /documents/{document_id}/status
# ============================================
@router.patch("/{document_id}/status")
async def update_status(
    request: Request,
    document_id: int,
    status: str = Form(...),
    family_member_id: int = Form(...),
    is_family: str = Form(default=""),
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
        new_status=status,
        prefer_family=(is_family == "1"),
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


# ============================================
# POST /documents/custom
# ============================================
@router.post("/custom")
async def create_custom(
    request: Request,
    member_ids: List[int] = Form(...),
    title: str = Form(...),
    notes: str = Form(default=""),
    link_url: str = Form(default=""),
    needs_notarization: str = Form(default=""),
    needs_apostille: str = Form(default=""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    for mid in member_ids:
        await create_custom_document(
            db=db,
            member_id=mid,
            household_id=current_user.household_id,
            title=title,
            notes=notes.strip() or None,
            link_url=link_url.strip() or None,
            creator_member_id=current_user.member_id,
            needs_notarization=bool(needs_notarization),
            needs_apostille=bool(needs_apostille),
        )

    # Return a refreshed list so ordering and section headers are always correct
    members = await get_all_household_members(db, current_user.household_id)
    all_member_ids = [m.id for m in members]
    result = await db.execute(
        select(PersonalDocument).where(
            PersonalDocument.member_id.in_(all_member_ids),
            PersonalDocument.is_custom == True,
        ).order_by(PersonalDocument.created_at.desc())
    )
    from collections import defaultdict
    docs_by_member: dict = defaultdict(list)
    for d in result.scalars().all():
        docs_by_member[d.member_id].append(d.to_dict())

    return templates.TemplateResponse(
        request,
        "fragments/custom_doc_list.html",
        {**base_context(request), "members": members, "docs_by_member": dict(docs_by_member), "is_admin": True},
    )


# ============================================
# DELETE /documents/{document_id}
# ============================================
@router.delete("/{document_id}")
async def delete_custom(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await delete_custom_document(
        db=db,
        document_id=document_id,
        household_id=current_user.household_id,
        requestor_member_id=current_user.member_id,
    )
    return Response(status_code=200)