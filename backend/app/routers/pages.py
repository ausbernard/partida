from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models.user import User
from app.services.document_service import get_member_documents, get_summary_stats
from app.services.member_service import get_all_household_members
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["pages"], redirect_slashes=False)

@router.get("/pages/tracker")
async def tracker_page(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    return templates.TemplateResponse(
        request,
        "fragments/tracker.html",
        {**base_context(request), "user": current_user},
    )

@router.get("/tabs")
async def tabs(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    members = await get_all_household_members(db, current_user.household_id)
    return templates.TemplateResponse(
        request,
        "fragments/tabs.html",
        {**base_context(request), "members": members},
    )

@router.get("/summary")
async def summary(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    context = await get_summary_stats(db, current_user.household_id)
    return templates.TemplateResponse(
        request,
        "fragments/summary.html",
        {**base_context(request), **context},
    )

@router.get("/members/{member_id}/documents")
async def member_documents(
    member_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    docs = await get_member_documents(
        db,
        member_id=member_id,
        household_id=current_user.household_id,
    )
    # Convert depends_on from dicts to IDs if needed
    for doc in docs:
        if "depends_on" in doc and doc["depends_on"]:
            # Check if first item is a dict
            if isinstance(doc["depends_on"][0], dict):
                doc["depends_on"] = [d["id"] for d in doc["depends_on"]]
    
    personal = [d for d in docs if "member_ids" not in d]
    shared   = [d for d in docs if "member_ids" in d]
    return templates.TemplateResponse(
        request,
        "fragments/member_docs.html",
        {
            **base_context(request),
            "personal_docs": personal,
            "shared_docs": shared,
            "family_member_id": member_id,
        },
    )