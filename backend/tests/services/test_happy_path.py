"""
Happy path integration tests for the immigration tracker.

Flow covered:
  1. Onboarding  — household + members + document seeding
  2. Documents   — listing, status updates
  3. Dependencies — blocked until dep is finished
  4. Queue        — priority scoring reflects status + timing
  5. Summary      — stats update after status changes

Run from backend/:
    PYTHONPATH=. pytest tests/services/test_happy_path.py -v
"""
import pytest
from datetime import date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.models import Base
from app.models.household import Household
from app.models.member import Member, MemberPermission, MemberRole
from app.models.user import User
from app.services.document_service import (
    get_member_documents,
    get_summary_stats,
    seed_household_documents,
    update_document_status,
)
from app.services.queue import Priority, build_member_queue

TEST_DATABASE_URL = "postgresql+asyncpg://kaus@localhost/visa_documents_test"


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def event_loop_policy():
    import asyncio
    return asyncio.DefaultEventLoopPolicy()


@pytest.fixture
async def db():
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def seeded(db):
    """Fully onboarded household: 2 adults + 1 child, all docs seeded."""
    household = Household(moving_situation="couple_with_children")
    db.add(household)
    await db.flush()

    primary = Member(
        household_id=household.id, name="Austin",
        role=MemberRole.ADULT, permission=MemberPermission.ADMIN,
    )
    spouse = Member(
        household_id=household.id, name="Sara",
        role=MemberRole.ADULT, permission=MemberPermission.ADMIN,
    )
    child = Member(
        household_id=household.id, name="Leo",
        role=MemberRole.CHILD, permission=MemberPermission.VIEWER,
    )
    db.add_all([primary, spouse, child])
    await db.flush()

    await seed_household_documents(
        db,
        household_id=household.id,
        adult_member_ids=[primary.id, spouse.id],
        child_member_ids=[child.id],
    )
    await db.commit()

    return {"db": db, "household": household, "primary": primary, "spouse": spouse, "child": child}


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_onboarding_seeds_documents(seeded):
    """Each adult gets personal docs; child gets reduced set; family docs created."""
    db, primary, spouse, child = seeded["db"], seeded["primary"], seeded["spouse"], seeded["child"]

    primary_docs = await get_member_documents(db, primary.id, seeded["household"].id)
    spouse_docs  = await get_member_documents(db, spouse.id,  seeded["household"].id)
    child_docs   = await get_member_documents(db, child.id,   seeded["household"].id)

    personal_primary = [d for d in primary_docs if "member_ids" not in d]
    personal_child   = [d for d in child_docs   if "member_ids" not in d]
    shared_primary   = [d for d in primary_docs if "member_ids" in d]

    assert len(personal_primary) > len(personal_child), "Adults have more personal docs than children"
    assert len(shared_primary) > 0, "Family shared docs must exist"
    assert all(d["status"] == "not_started" for d in primary_docs), "All docs start as not_started"


@pytest.mark.asyncio
async def test_status_update_persists(seeded):
    """Updating a doc status is persisted and reflected in listing."""
    db, primary = seeded["db"], seeded["primary"]
    docs = await get_member_documents(db, primary.id, seeded["household"].id)
    personal = [d for d in docs if "member_ids" not in d]
    doc = personal[0]

    await update_document_status(db, doc["id"], primary.id, seeded["household"].id, "in_progress")

    updated_docs = await get_member_documents(db, primary.id, seeded["household"].id)
    updated = next(d for d in updated_docs if d["id"] == doc["id"])
    assert updated["status"] == "in_progress"


@pytest.mark.asyncio
async def test_dependency_blocks_progress(seeded):
    """Cannot advance apostille doc before FBI check is finished."""
    from fastapi import HTTPException

    db, primary = seeded["db"], seeded["primary"]
    docs = await get_member_documents(db, primary.id, seeded["household"].id)
    personal = [d for d in docs if "member_ids" not in d]

    apostille = next((d for d in personal if "Apostil" in d["title"]), None)
    if apostille is None:
        pytest.skip("No apostille doc found for this member")

    with pytest.raises(HTTPException) as exc:
        await update_document_status(db, apostille["id"], primary.id, seeded["household"].id, "in_progress")

    assert exc.value.status_code == 409
    assert "Complete first" in exc.value.detail


@pytest.mark.asyncio
async def test_dependency_unblocks_after_parent_finished(seeded):
    """Apostille can be advanced once FBI check is finished."""
    db, primary = seeded["db"], seeded["primary"]
    docs = await get_member_documents(db, primary.id, seeded["household"].id)
    personal = [d for d in docs if "member_ids" not in d]

    fbi = next((d for d in personal if d["title"] == "FBI Background Check"), None)
    apostille = next((d for d in personal if "Apostil" in d["title"]), None)
    if not fbi or not apostille:
        pytest.skip("FBI or apostille doc not found")

    await update_document_status(db, fbi["id"], primary.id, seeded["household"].id, "finished")
    # Should not raise now that FBI is finished
    await update_document_status(db, apostille["id"], primary.id, seeded["household"].id, "in_progress")

    updated = await get_member_documents(db, primary.id, seeded["household"].id)
    ap = next(d for d in updated if d["id"] == apostille["id"])
    assert ap["status"] == "in_progress"


@pytest.mark.asyncio
async def test_queue_in_progress_lead_time_scores_high(seeded):
    """An in_progress lead-time doc scores HIGH (DO NOW) regardless of timing."""
    db, primary, household = seeded["db"], seeded["primary"], seeded["household"]
    docs = await get_member_documents(db, primary.id, household.id)
    personal = [d for d in docs if "member_ids" not in d]

    fbi = next((d for d in personal if d["title"] == "FBI Background Check"), None)
    if not fbi:
        pytest.skip("No FBI check doc found")

    await update_document_status(db, fbi["id"], primary.id, household.id, "in_progress")

    # Use a far-future anchor so timing alone would score MEDIUM
    anchor = date.today() + timedelta(days=365)
    queue = await build_member_queue(db, primary.id, household.id, anchor)

    fbi_item = next((i for i in queue if i.document_id == fbi["id"]), None)
    assert fbi_item is not None
    assert fbi_item.priority == Priority.HIGH, "In-progress lead-time doc must score HIGH"


@pytest.mark.asyncio
async def test_queue_not_started_lead_time_far_away_scores_medium(seeded):
    """A not_started lead-time doc with far anchor scores MEDIUM (TO DO)."""
    db, primary, household = seeded["db"], seeded["primary"], seeded["household"]
    docs = await get_member_documents(db, primary.id, household.id)
    personal = [d for d in docs if "member_ids" not in d]

    fbi = next((d for d in personal if d["title"] == "FBI Background Check"), None)
    if not fbi:
        pytest.skip("No FBI check doc found")

    anchor = date.today() + timedelta(days=365)
    queue = await build_member_queue(db, primary.id, household.id, anchor)

    fbi_item = next((i for i in queue if i.document_id == fbi["id"]), None)
    assert fbi_item is not None
    assert fbi_item.priority == Priority.MEDIUM


@pytest.mark.asyncio
async def test_summary_stats_reflect_updates(seeded):
    """Overall stats update correctly after status changes."""
    db, primary, household = seeded["db"], seeded["primary"], seeded["household"]
    docs = await get_member_documents(db, primary.id, household.id)
    personal = [d for d in docs if "member_ids" not in d]

    # Mark two docs finished
    for doc in personal[:2]:
        await update_document_status(db, doc["id"], primary.id, household.id, "finished")

    ctx = await get_summary_stats(db, household.id)
    stats = ctx["member_stats"][primary.id]

    assert stats["finished"] >= 2
    assert stats["total"] > 0
    assert ctx["ov_finished"] >= 2
