import logging
import os

from app.models import Base

logger = logging.getLogger(__name__)
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

load_dotenv(override=False)


# Replace with PostgreSQL connection string
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+asyncpg://kaus@localhost/visa_documents')
DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://")
DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")

engine = create_async_engine(DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def init_db():
    """Create all tables"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ready")

async def drop_db():
    """Drop all tables (⚠️ use with caution)"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("Database tables dropped")

async def get_db():
    """Get database session"""
    async with SessionLocal() as db:
        try: 
            yield db
        finally:
            await db.close()