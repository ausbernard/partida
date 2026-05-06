import logging
import os
from contextlib import asynccontextmanager

import sqlalchemy as sa
from app.core.config import settings
from app.core.firebase import init_firebase
from app.database import get_db, init_db
from app.dependencies import get_current_user, get_current_user_or_none, templates
from app.models.user import User
from app.routers import (
    auth,
    documents,
    feedback,
    households,
    invites,
    members,
    onboarding,
    pages,
)
from app.routers.settings import router as settings_router
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.exceptions import HTTPException as StarletteHTTPException

logging.getLogger("app").setLevel(logging.INFO)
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

def _500_ctx() -> dict:
    return {"feedback_email": settings.feedback_email}

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    body = None
    try:
        body = await request.json()
    except Exception:
        pass
    logger.warning(
        "422 Validation error | %s %s | errors=%s | body=%s",
        request.method, request.url.path, exc.errors(), body
    )
    return JSONResponse({"detail": exc.errors()}, status_code=422)

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    wants_html = "text/html" in request.headers.get("accept", "")
    if exc.status_code in (401, 403) and wants_html:
        return RedirectResponse(url="/", status_code=302)
    if exc.status_code == 404 and wants_html:
        return templates.TemplateResponse(request, "pages/404.html", {}, status_code=404)
    if exc.status_code >= 500 and wants_html:
        return templates.TemplateResponse(request, "pages/500.html", _500_ctx(), status_code=exc.status_code)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    if "text/html" in request.headers.get("accept", ""):
        return templates.TemplateResponse(request, "pages/500.html", _500_ctx(), status_code=500)
    return JSONResponse({"detail": "Internal server error"}, status_code=500)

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
app.include_router(invites.router)
app.include_router(feedback.router)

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
        "firebase_auth_domain":        settings.firebase_auth_domain,
        "firebase_project_id":         settings.firebase_project_id,
        "firebase_storage_bucket":     settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":             settings.firebase_app_id,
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

# ── Firebase auth action handler (password reset link) ───────────────────────
@app.get("/__/auth/action")
async def auth_action(request: Request):
    return templates.TemplateResponse(request, "pages/auth_action.html", {
        "firebase_api_key":             settings.firebase_api_key,
        "firebase_auth_domain":         settings.firebase_auth_domain,
        "firebase_project_id":          settings.firebase_project_id,
        "firebase_storage_bucket":      settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":              settings.firebase_app_id,
    })

# ── Forgot password ───────────────────────────────────────────────────────────
@app.get("/auth/forgot-password")
async def forgot_password(
    request: Request,
    current_user: User | None = Depends(get_current_user_or_none),
):
    if current_user is not None:
        return RedirectResponse(url="/dashboard", status_code=302)

    return templates.TemplateResponse(request, "pages/forgot_password.html", {
        "request": request,
        "firebase_api_key":             settings.firebase_api_key,
        "firebase_auth_domain":         settings.firebase_auth_domain,
        "firebase_project_id":          settings.firebase_project_id,
        "firebase_storage_bucket":      settings.firebase_storage_bucket,
        "firebase_messaging_sender_id": settings.firebase_messaging_sender_id,
        "firebase_app_id":              settings.firebase_app_id,
    })


# ── Terms ─────────────────────────────────────────────────────────────────────
@app.get("/terms")
async def terms_page(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    if current_user.terms_accepted:
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse(request, "pages/terms.html", {"request": request})


# ── Dashboard — household home ────────────────────────────────────────────────
@app.get("/dashboard")
async def dashboard(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    if not current_user.terms_accepted:
        return RedirectResponse(url="/terms", status_code=302)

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

# ── Public legal / help pages ────────────────────────────────────────────────
@app.get("/privacy")
async def privacy_page(request: Request):
    return templates.TemplateResponse(request, "pages/privacy.html", {"request": request})

@app.get("/legal/terms")
async def legal_terms_page(request: Request):
    return templates.TemplateResponse(request, "pages/legal_terms.html", {"request": request})

@app.get("/help")
async def help_page(request: Request):
    return templates.TemplateResponse(request, "pages/help.html", {"request": request})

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


