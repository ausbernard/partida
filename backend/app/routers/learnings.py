import logging

from app.dependencies import base_context, templates
from app.schemas.learning import ProgressUpdate
from app.services import learning_service
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/pages/learning", response_class=HTMLResponse, redirect_slashes=False)
async def learning_page(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/learning.html", {
            **base_context(request),
        }
    )

# ── Fragments (HTML responses for HTMX) ────────────────────────────────────

# ── API endpoints (JSON) ───────────────────────────────────────────────────
@router.get("/api/verbs")
async def get_verbs_api(page: int = 1, per_page: int = 50):
    """JSON endpoint for fetching verbs (if needed)"""
    verbs = learning_service.get_all_verbs_pagination(page, per_page)
    
    if "status_code" in verbs and verbs.get("status_code") != 200:
        description = verbs.get("error_description") or verbs.get("error") or "Unknown error"
        return HTMLResponse(
            content=f'<div class="error-banner">⚠ {description}</div>',
            status_code=verbs.get("status_code", 500),
        )

    return verbs

@router.get("/api/verb")
async def get_verb_api(rank: int = None):
    """JSON endpoint for getting a verb (if needed)"""
    verb = learning_service.get_random_verb(rank)

    if "status_code" in verb and verb.get("status_code") != 200:
        description = verb.get("error_description") or verb.get("error") or "Unknown error"
        return HTMLResponse(
            content=f'<div class="error-banner">⚠ {description}</div>',
            status_code=verb.get("status_code", 500),
        )

    return verb

@router.post("/api/verb/progress")
async def update_verb_progress_api(progress: ProgressUpdate):
    """JSON endpoint for updating verb progress"""
    try:
        # print(f"📥 Received progress update: verb_id={progress.verb_id}, correct={progress.correct}")
        
        updated_verb = learning_service.update_verb_status(progress.verb_id, progress.correct)
        
        # print(f"📤 Service returned: {updated_verb}")
        
        if "status_code" in updated_verb and updated_verb.get("status_code") != 200:
            return JSONResponse(
                status_code=updated_verb.get("status_code", 500),
                content={"error": updated_verb.get("error", "Unknown error")}
            )
        
        return {"success": True, "verb": updated_verb}
        
    except Exception as e:
        logging.getLogger(__name__).error(f"{type(e).__name__}: {e}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )