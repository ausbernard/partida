# from app.routers import learnings
import logging
import os
from contextlib import asynccontextmanager

import sqlalchemy as sa
from app.core.config import settings
from app.core.firebase import init_firebase
from app.database import get_db, init_db
from app.dependencies import (
    get_current_user,
    get_current_user_no_onboarding_check,
    get_current_user_or_none,
    require_lawyer,
    templates,
)
from app.models.user import User
from app.routers import (
    auth,
    documents,
    households,
    lawyers,
    members,
    messages,
    onboarding,
    pages,
)
from app.routers.settings import router as settings_router
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

APP_DIR      = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR  = os.path.dirname(APP_DIR)
REPO_ROOT    = os.path.dirname(BACKEND_DIR)
FRONTEND_DIR = os.path.join(REPO_ROOT, "frontend")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up...")
    logger.info("Checking database...")
    await init_db()
    logger.info("Database ready")
    logger.info("Checking Firebase...")
    init_firebase()
    logger.info("Firebase ready")
    yield
    logger.info("Shutting down...")

app = FastAPI(title="Partida", lifespan=lifespan, redirect_slashes=False)

# ── Static files ──────────────────────────────────────────────────────────────
app.mount(
    "/static",
    StaticFiles(directory=os.path.join(FRONTEND_DIR, "static")),
    name="static",
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(onboarding.router)
app.include_router(members.router)
app.include_router(documents.router)
app.include_router(households.router)
app.include_router(pages.router)
app.include_router(settings_router)
app.include_router(lawyers.router)
app.include_router(messages.router)

# ── Exception handlers ───────────────────────────────────────────────────────
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code == 401:
        return RedirectResponse(url="/", status_code=302)
    if exc.status_code == 403:
        return RedirectResponse(url="/dashboard", status_code=302)
    raise exc

# ── Root — login gate ─────────────────────────────────────────────────────────
@app.get("/")
async def index(
    request: Request,
    current_user: User | None = Depends(get_current_user_or_none)
):
    """
    Always the entry point.
    - Valid session cookie → redirect to /dashboard
    - No cookie / invalid / expired → serve login page
    """
    if current_user is not None:
        return RedirectResponse(url="/dashboard", status_code=302)
 
    return templates.TemplateResponse(request, "pages/login.html", {
        "request": request,
        "firebase_api_key":            settings.firebase_api_key,
        "firebase_auth_domain":         settings.firebase_auth_domain,
        "firebase_project_id":          settings.firebase_project_id,
        "firebase_storage_bucket":      settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":              settings.firebase_app_id,
    })

# ── Signup ─────────────────────────────────────────────────────────

@app.get("/auth/register")
async def register(
    request: Request,
    current_user: User | None = Depends(get_current_user_or_none),
):
    # Already logged in — no reason to be here
    if current_user is not None:
        return RedirectResponse(url="/dashboard", status_code=302)

    return templates.TemplateResponse(request, "pages/signup.html", {
        "request": request,
        "firebase_api_key":             settings.firebase_api_key,
        "firebase_auth_domain":         settings.firebase_auth_domain,
        "firebase_project_id":          settings.firebase_project_id,
        "firebase_storage_bucket":      settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":              settings.firebase_app_id,
    })

# ── Dashboard — household home ────────────────────────────────────────────────
@app.get("/dashboard")
async def dashboard(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """
    Household home. Requires a valid session.
    get_current_user raises on failure → FastAPI returns 401,
    which auth.py catches and redirects to /.
    """
    from app.models.user import PlatformRole
    if current_user.platform_role == PlatformRole.LAWYER:
        return RedirectResponse(url="/lawyer", status_code=302)

    return templates.TemplateResponse(
        request,
        "base.html",
        {
            "request": request,
            "user": current_user,
            "firebase_api_key":             settings.firebase_api_key,
            "firebase_auth_domain":         settings.firebase_auth_domain,
            "firebase_project_id":          settings.firebase_project_id,
            "firebase_storage_bucket":      settings.firebase_storage_bucket,
            "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
            "firebase_app_id":              settings.firebase_app_id,
        },
    )

# ── Lawyer portal ────────────────────────────────────────────────────────────
@app.get("/lawyer")
async def lawyer_portal(request: Request, lawyer: User = Depends(require_lawyer)):
    lawyer_name = lawyer.full_name or lawyer.email.split("@")[0]
    return templates.TemplateResponse(request, "lawyer_portal.html", {
        "request":     request,
        "lawyer_name": lawyer_name,
    })

# ── Invite redemption ────────────────────────────────────────────────────────
@app.get("/invite/{token}")
async def invite_landing(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user_no_onboarding_check),
):
    from app.services.invite_service import accept_invite, get_invite_by_token

    # Logged-in user
    if current_user:
        from app.models.user import PlatformRole
        # Lawyers shouldn't be accepting client invites
        if current_user.platform_role == PlatformRole.LAWYER:
            return RedirectResponse(url="/lawyer", status_code=302)
        try:
            await accept_invite(db, token, current_user.id)
        except Exception:
            pass  # already accepted or expired — still send them to dashboard
        return RedirectResponse(url="/dashboard", status_code=302)

    # Validate token before showing the landing page
    try:
        invite = await get_invite_by_token(db, token)
    except HTTPException as exc:
        return templates.TemplateResponse(request, "pages/invite_invalid.html", {
            "request": request,
            "detail":  exc.detail,
        })

    # Look up the inviting lawyer's name
    from sqlalchemy import select as sa_select
    invited_by_name = "Your immigration lawyer"
    if invite.invited_by:
        result = await db.execute(sa_select(User).where(User.id == invite.invited_by))
        inviter = result.scalar_one_or_none()
        if inviter:
            invited_by_name = inviter.full_name or inviter.email

    return templates.TemplateResponse(request, "pages/invite.html", {
        "request":          request,
        "token":            token,
        "invited_by_name":  invited_by_name,
        "client_email":     invite.email or "",
        "firebase_api_key":            settings.firebase_api_key,
        "firebase_auth_domain":        settings.firebase_auth_domain,
        "firebase_project_id":         settings.firebase_project_id,
        "firebase_storage_bucket":     settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":             settings.firebase_app_id,
    })


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    from datetime import datetime, timezone
    db_ok = True
    try:
        await db.execute(sa.text("SELECT 1"))
    except Exception:
        db_ok = False

    status = "ok" if db_ok else "degraded"
    return {
        "status": status,
        "db": "ok" if db_ok else "error",
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

# ── Dev only ──────────────────────────────────────────────────────────────────
@app.get("/protected-test")
async def protected_test(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    return {"status": "ok", "user_id": current_user.id, "email": current_user.email}
    
@app.get("/dev/clear-session")
async def clear_session():
    response = RedirectResponse(url="/", status_code=302)
    response.delete_cookie(key="session")
    return response

