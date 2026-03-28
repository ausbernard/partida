from datetime import date

from app.database import get_db
from app.dependencies import base_context, get_current_user, templates
from app.models.household import Household
from app.models.user import User
from app.services.document_service import get_member_documents, get_summary_stats
from app.services.member_service import get_all_household_members
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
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

# @router.get("/summary")
# async def summary(
#     request: Request,
#     db: AsyncSession = Depends(get_db),
#     current_user: User = Depends(get_current_user),
# ):
#     context = await get_summary_stats(db, current_user.household_id)
#     return templates.TemplateResponse(
#         request,
#         "fragments/summary.html",
#         {**base_context(request), **context},
#     )

@router.get("/summary")
async def summary(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ctx = await get_summary_stats(db, current_user.household_id)

    # Fetch household for appointment banner
    result = await db.execute(
        select(Household).where(Household.id == current_user.household_id)
    )
    household = result.scalar_one()

    # Bridge member_stats → members list
    members = [
        {
            "id":          mid,
            "name":        ctx["member_labels"][mid],
            "total":       ctx["member_stats"][mid]["total"],
            "done":        ctx["member_stats"][mid]["finished"],
            "in_progress": ctx["member_stats"][mid]["inprog"],
            "pct":         round(
                               ctx["member_stats"][mid]["finished"] /
                               ctx["member_stats"][mid]["total"] * 100
                           ) if ctx["member_stats"][mid]["total"] else 0,
        }
        for mid in ctx["all_members"]
    ]

    # Bridge flat ov_ keys → overall dict
    overall = {
        "total":       ctx["ov_total"],
        "finished":    ctx["ov_finished"],
        "in_progress": ctx["ov_inprog"],
        "blocked":     ctx["ov_blocked"],
        "not_started": ctx["ov_notstart"],
        "pct":         ctx["ov_pct"],
    }

    # Bridge grouped_personal + family_docs → flat documents list
    class StatusObj:
        def __init__(self, value):
            self.value = value.replace("not_started", "notstarted").replace("in_progress", "started")
            self.label = value.replace("_", " ").title()

    documents = []
    doc_num = 1
    for title, docs in ctx["grouped_personal"].items():
        # group by title — one row per title, statuses keyed by member_id
        raw_statuses = {doc["family_member_id"]: StatusObj(doc["status"]) for doc in docs}
        statuses = {mid: raw_statuses[mid] for mid in ctx["all_members"] if mid in raw_statuses}
        first = docs[0]
        documents.append({
            "id":         first["id"],
            "num":        doc_num,
            "title":      title,
            "note":       first.get("note") or "",
            "shared":     False,
            "depends_on": first.get("depends_on_ids", [None])[0] if first.get("depends_on_ids") else None,
            "category":   "Personal Documents",
            "statuses":   statuses,
        })
        doc_num += 1

    for doc in ctx["family_docs"]:
        fam_member_id = doc["member_ids"][0] if doc.get("member_ids") else None
        fam_statuses = {fam_member_id: StatusObj(doc["status"])} if fam_member_id else {}
        documents.append({
            "id":         doc["id"],
            "num":        doc_num,
            "title":      doc["title"],
            "note":       doc.get("note") or "",
            "shared":     True,
            "depends_on": None,
            "category":   "Shared",
            "statuses":   fam_statuses,
        })
        doc_num += 1

    # status_options for the picker dropdowns
    status_options = [
        StatusObj("not_started"),
        StatusObj("in_progress"),
        StatusObj("finished"),
        StatusObj("blocked"),
    ]

    return templates.TemplateResponse(
        request,
        "fragments/summary.html",
        {
            **base_context(request),
            **ctx,
            "household":         household,
            "members":           members,
            "overall":           overall,
            "documents":         documents,
            "status_options":    status_options,
            "today":             date.today(),
            "validation_issues": [],
        },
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