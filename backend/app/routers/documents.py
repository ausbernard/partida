from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from app.dependencies import templates
from app.services import document_service
from app.database import get_db
from collections import defaultdict

router = APIRouter()

# ── Status metadata (also imported by main.py for Jinja2 globals) ──────────
STATUS_META = {
    "not_started": ("Not Started", "s-notstarted"),
    "in_progress":  ("In Progress",  "s-started"),
    "finished":     ("Finished",     "s-finished"),
    "blocked":      ("Blocked",      "s-blocked"),
}

ALL_STATUSES = [
    ("not_started", "Not Started", "s-notstarted"),
    ("in_progress",  "In Progress",  "s-started"),
    ("finished",     "Finished",     "s-finished"),
    ("blocked",      "Blocked",      "s-blocked"),
]


# ── Pages ──────────────────────────────────────────────────────────────────
@router.get("/pages/tracker")
async def documents_page(request: Request):
    return templates.TemplateResponse("pages/documents.html", {"request": request})


# ── Fragments ──────────────────────────────────────────────────────────────
@router.get("/tabs")
async def get_tabs(request: Request):
    db = next(get_db())
    names = document_service.get_member_display_names(db)
    all_members = ["primary", "spouse", "child_1", "child_2"]

    members = [
        {"id": m, "display_name": names.get(m, m.replace("_", " ").title())}
        for m in all_members
    ]
    return templates.TemplateResponse(
        "fragments/tabs.html",
        {"request": request, "members": members},
    )


@router.put("/members/{member_id}/name")
async def update_member_name(request: Request, member_id: str, name: str = Form(...)):
    result = document_service.update_member_display_name(member_id, name)

    if result.get("status_code") not in (200, 201):
        return HTMLResponse(content=result["error_description"], status_code=result["status_code"])

    clean_name = name.strip()
    return templates.TemplateResponse(
        "fragments/member_name_label.html",
        {"request": request, "member_id": member_id, "display_name": clean_name},
    )


@router.get("/members/{family_member_id}/documents")
async def list_member_documents(request: Request, family_member_id: str):
    result = document_service.list_documents(family_member_id)

    if result.get("status_code") != 200:
        return HTMLResponse(
            content=f'<div class="error-banner">⚠ {result["error_description"]}</div>',
            status_code=result.get("status_code", 500),
        )

    docs = result["success_description"]
    personal_docs = [d for d in docs if "family_member_id" in d]
    shared_docs   = [d for d in docs if "family_members" in d]

    return templates.TemplateResponse(
        "fragments/member_docs.html",
        {
            "request": request,
            "family_member_id": family_member_id,
            "personal_docs": personal_docs,
            "shared_docs": shared_docs,
        },
    )

@router.put("/documents/{document_id}/status")
async def update_status(
    request: Request,
    document_id: int,
    family_member_id: str = Form(...),
    status: str = Form(...),
):
    result = document_service.update_document_status(document_id, family_member_id, status)
    print("DEBUG update_status result:", result)

    if result.get("status_code") != 200:
        error = result["error"]
        desc  = result["error_description"]

        if error == "dependencies_not_met":
            unmet = ", ".join(f"#{d}" for d in desc)
            return templates.TemplateResponse(
                "fragments/status_badge_fragment.html",
                {
                    "request": request,
                    "document_id": document_id,
                    "family_member_id": family_member_id,
                    "status": "blocked",
                    "tooltip": f"Blocked: finish {unmet} first",
                },
                status_code=409,
            )
        return HTMLResponse(
            content=f'<span class="status-badge s-na" title="{desc}"><span class="status-dot"></span>Error</span>',
            status_code=400,
        )

    new_status = result["success_description"]
    print("DEBUG new_status:", new_status)

    return templates.TemplateResponse(
        "fragments/status_badge_fragment.html",
        {
            "request": request,
            "document_id": document_id,
            "family_member_id": family_member_id,
            "status": new_status.value,
            "tooltip": "",
        },
    )


@router.get("/summary")
async def summary(request: Request):
    db = next(get_db())
    member_labels = document_service.get_member_display_names(db)
    all_members = ["primary", "spouse", "child_1", "child_2"]

    # ── Member stats ──────────────────────────────────────────────────────
    member_stats = {}
    all_personal_docs = []
    all_family_docs   = []
    unique_family_doc_ids = set()

    for m in member_labels:
        result = document_service.list_documents(m)
        if result.get("status_code") != 200:
            continue

        docs = result["success_description"]
        personal_docs_for_member = []
        family_docs_for_member   = []

        for doc in docs:
            if "family_members" in doc:
                family_docs_for_member.append(doc)
                if doc["id"] not in unique_family_doc_ids:
                    unique_family_doc_ids.add(doc["id"])
                    all_family_docs.append(doc)
            else:
                all_personal_docs.append(doc)
                personal_docs_for_member.append(doc)

        all_member_docs = personal_docs_for_member + family_docs_for_member
        total    = len(all_member_docs)
        finished = sum(1 for d in all_member_docs if d.get("status") == "finished")
        inprog   = sum(1 for d in all_member_docs if d.get("status") == "in_progress")
        blocked  = sum(1 for d in all_member_docs if d.get("status") == "blocked")
        notstart = sum(1 for d in all_member_docs if d.get("status") == "not_started")

        member_stats[m] = dict(
            total=total,
            finished=finished,
            inprog=inprog,
            blocked=blocked,
            notstart=notstart,
        )

    # ── Overall totals ────────────────────────────────────────────────────
    all_unique_docs = all_personal_docs + all_family_docs
    ov_total    = len(all_unique_docs)
    ov_finished = sum(1 for d in all_unique_docs if d["status"] == "finished")
    ov_inprog   = sum(1 for d in all_unique_docs if d["status"] == "in_progress")
    ov_blocked  = sum(1 for d in all_unique_docs if d["status"] == "blocked")
    ov_notstart = sum(1 for d in all_unique_docs if d["status"] == "not_started")
    ov_pct      = round(ov_finished / ov_total * 100) if ov_total else 0

    fin_w = round(ov_finished / ov_total * 100) if ov_total else 0
    inp_w = round(ov_inprog   / ov_total * 100) if ov_total else 0
    blk_w = round(ov_blocked  / ov_total * 100) if ov_total else 0

    # Group personal docs by title — convert defaultdict → plain dict for Jinja2
    grouped = defaultdict(list)
    for doc in all_personal_docs:
        grouped[doc["title"]].append(doc)

    return templates.TemplateResponse(
        "fragments/summary.html",
        {
            "request": request,
            "member_labels": member_labels,
            "member_stats": member_stats,
            "all_members": all_members,
            "ov_total": ov_total,
            "ov_finished": ov_finished,
            "ov_inprog": ov_inprog,
            "ov_blocked": ov_blocked,
            "ov_notstart": ov_notstart,
            "ov_pct": ov_pct,
            "fin_w": fin_w,
            "inp_w": inp_w,
            "blk_w": blk_w,
            "grouped_personal": dict(grouped),
            "family_docs": all_family_docs,
        },
    )
