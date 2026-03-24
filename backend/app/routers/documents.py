from fastapi import APIRouter, Form, Request, Depends
from fastapi.responses import HTMLResponse
from app.dependencies import templates, get_current_user
from app.services.document_service import get_member_documents, update_document_status
from app.database import get_db
from collections import defaultdict
import logging
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import User

router = APIRouter(prefix="/documents", tags=["document"])

# ============================================
# REQUEST SCHEMA
# ============================================
class UpdateStatusRequest(BaseModel):
    status: str

# ============================================
# GET /documents/{member_id}
# ============================================
@router.get("/{member_id}", response_model=None)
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
    document_id: int,
    payload: UpdateStatusRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    ### Update a document's status

    **Valid statuses:** not_started, in_progress, blocked, finished

    **Guards:**
    - Must be authenticated + onboarded
    - Member must belong to current user's household
    - Dependencies must be finished before marking finished
    """
    
    updated_doc_status = await update_document_status(
        db=db,
        document_id=document_id,
        member_id=current_user.member_id,
        household_id=current_user.household_id,
        new_status=payload.status
    )
    
    return updated_doc_status

