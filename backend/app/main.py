# from app.routers import learnings
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from app.dependencies import templates
# from app.routers import documents
# from app.routers.documents import STATUS_META, ALL_STATUSES
from app.database import init_db
from app.routers import auth, onboarding, members, documents
import os
from app.core.firebase import init_firebase
from app.dependencies import templates, get_current_user
from app.models.user import User

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Starting up...")
    print("📁...checking database...")
    await init_db()
    print("✅ Database ready!")
    print("🔥... checking firebase...")
    init_firebase()
    print("✅ Firebase ready!")
    yield
    print("👋 Shutting down...")

app = FastAPI(title="Partida", lifespan=lifespan)

# app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

app.include_router(auth.router)
app.include_router(onboarding.router)
app.include_router(members.router)
app.include_router(documents.router)

@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse("base.html", {"request": request})

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/protected-test")
async def protected_test(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    return {"status": "ok", "user_id": current_user.id, "email": current_user.email}
    
