# tests/integration/test_user_service_integration.py
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.services import user_service
from app.models import Base, User, Member, Household
from app.models.member import MemberRole, MemberPermission
import os

# Force the test database URL by overriding env var
os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:postgres@localhost/test_db"

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost/test_db"
print(f"Connecting with: {TEST_DATABASE_URL}")

@pytest.fixture
async def session():
    """Create a clean test database session"""
    # Create engine
    engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=NullPool,
        echo=True  # Set to False in production tests
    )
    
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)  # Clean start
        await conn.run_sync(Base.metadata.create_all)
    
    # Create session
    async_session_maker = sessionmaker(
        engine, 
        class_=AsyncSession, 
        expire_on_commit=False
    )
    
    # Provide session to test
    async with async_session_maker() as session:
        yield session
    
    # Cleanup
    await engine.dispose()

@pytest.mark.asyncio
async def test_create_and_retrieve_user(session): 
    """Test creating and retrieving a user"""
    
    # Create household
    household = Household(name="Test Family")
    session.add(household)
    await session.flush()
    
    # Create member
    member = Member(
        household_id=household.id,
        name="Test Member",
        role=MemberRole.ADULT,
        permission=MemberPermission.ADMIN,
        status="active"
    )
    session.add(member)
    await session.flush()
    
    # Create user
    user = await user_service.create_user_from_firebase(
        db=session,  # Pass the session
        firebase_uid="integration123",
        email="test@example.com",
        member_id=member.id,
        household_id=household.id,
        full_name="Integration Test"
    )
    
    # Verify user was created
    assert user.id is not None
    assert user.firebase_uid == "integration123"
    assert user.email == "test@example.com"
    assert user.member_id == member.id
    assert user.household_id == household.id
    
    # Retrieve and verify
    retrieved = await user_service.get_user_by_firebase_uid(session, "integration123")
    assert retrieved.id == user.id