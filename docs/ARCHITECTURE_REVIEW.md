# Architecture Review

**Lenses:** Maintainability · Reliability · Scalability (Load)

---

## Maintainability — C+

### Structural problems

**1. HTML generation co-located with routing logic** (`routers/documents.py`)

The router file is 380 lines of interleaved HTTP logic + string-concatenated HTML. `summary()` alone is ~180 lines. When UI needs to change, you're editing routing code. The fix is Jinja2 templates — FastAPI has `Jinja2Templates` built-in. Even a lightweight `templates/` directory would dramatically improve this.

**2. Duplicated dependency-checking logic**

`document_service.py:177-194` and `225-243` are near-identical blocks — one for personal docs, one for family docs. If the rule changes (e.g., "only check *direct* dependencies"), you have to update both places. Extract to a helper: `_check_dependencies(db, depends_on_ids)`.

**3. Hardcoded member list in 3+ places**

```python
# documents.py:16
all_members = ["primary", "spouse", "child_1", "child_2"]
# documents.py:129
all_members = ["primary", "spouse", "child_1", "child_2"]
# document_service.py:75-79
default_names = { "primary": "You", "spouse": "Spouse", ... }
```

Adding `child_3` means hunting across files. This should come from the `FamilyMemberType` enum, which is the single source of truth.

**4. Inconsistent session ownership**

`get_member_display_names(db)` accepts a session but then **closes it** in `finally` at `document_service.py:95`. The caller's session is now dead. The callee should never close a session it didn't create. `get_document_status` correctly uses the passed session without closing it — that pattern is right.

**5. Debug prints left in production code**

`documents.py:98`, `:115`, `:128` — three `print("DEBUG ...")` statements in production paths.

---

## Reliability — C

### Actual bugs

**1. Column defaults evaluated at class-definition time**

`models/document.py:90-91`:
```python
# BAD — .isoformat() called once at import time; every row gets the same frozen timestamp
created_at  = Column(DateTime, default=datetime.now(timezone.utc).isoformat())
last_updated = Column(DateTime, default=datetime.now(timezone.utc).isoformat())

# CORRECT — pass a callable so SQLAlchemy calls it per-insert
created_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))
last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))
```

Same issue on `FamilyDocument` at `models/document.py:126-127`.

**2. Timestamp type mismatch**

Column type is `DateTime` but the default is a `str` (from `.isoformat()`). Then in the service, personal docs assign `.isoformat()` strings (`document_service.py:202-203`) while family docs assign `datetime` objects (`252-254`). Data in the column will be inconsistent across rows.

**3. Mutable default on ARRAY columns**

`models/document.py:92, 129`:
```python
# BAD — shared mutable object across all instances
depends_on_ids = Column(ARRAY(Integer), default=[])

# CORRECT — pass a callable
depends_on_ids = Column(ARRAY(Integer), default=list)
```

**4. `scoped_session` + `db.close()` semantics**

`database.py:14` uses `scoped_session`. With scoped sessions, `db.close()` *returns* the session to the registry but doesn't remove it. You need `SessionLocal.remove()` to fully release the thread-local session back to the pool. This can cause stale sessions to be reused across requests.

**5. Async routes with synchronous DB calls**

All routes are `async def` but call synchronous SQLAlchemy. This blocks the event loop during every DB query. Under any concurrent load, requests queue behind each other. Options:
- Switch routes to `def` (sync) and run multiple uvicorn workers
- Switch to async SQLAlchemy + `asyncpg`

**6. XSS via name injection**

`documents.py:56`: `{clean_name.upper()}` is raw string interpolation into HTML. A name like `<script>alert(1)</script>` would execute. Same issue at `:38` (tab names) and `:200` (member card labels). Use `html.escape()` on any user-supplied string before interpolating into HTML.

---

## Scalability (Load) — B- for current scale, D for growth

For 1 family (current use): perfectly fine. The data set is tiny, query times are negligible.

### Structural issues that cap scale

**1. N+1 queries in `summary()`**

`documents.py:139-145` loops over all members and calls `list_documents(m)` per member. Each call opens a new session and runs 2 queries (personal + family). That's **8 DB queries per `/summary` request**, which fires **every 10 seconds** from the frontend. For 1 user this is fine; for 10 browser tabs it's 80 queries/10s on mostly-static data.

Fix: fetch all personal and family docs in 2 queries, then group in Python.

**2. No indexes on filtered columns**

`personal_documents.family_member_id` is filtered on every request but has no index beyond the primary key. `FamilyDocument.family_members.any(member_enum)` does a full table scan with an array containment check.

```python
# Add to PersonalDocument model
__table_args__ = (
    Index('idx_personal_docs_member', 'family_member_id'),
)
```

**3. Client-side polling architecture**

The 10-second `GET /summary` poll is a simplicity win now. WebSockets or SSE would be the upgrade path for multi-user scenarios.

**4. No DB connection pool tuning**

`database.py:13`: `create_engine(DATABASE_URL)` uses defaults. At minimum, add `pool_pre_ping=True` to detect stale connections after idle periods:

```python
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
```

---

## What's Good

- **Service layer error contract** is clean and consistent — the `{error, error_description, status_code}` dict makes every caller predictable.
- **Pydantic validation at the boundary** is the right instinct — invalid data is caught before it touches the DB.
- **Two-table split** (personal vs family docs) is a solid modeling decision that's conceptually clear.
- **HTMX + server-side rendering** is genuinely the right tool here — you avoided SPA complexity without sacrificing interactivity.
- **Dependency enforcement at write time** (not read time) is correct — you validate before committing, not on display.

---

## Priority Fix List

| Priority | Issue | File | Line |
|---|---|---|---|
| Bug | Column defaults frozen at import time | `models/document.py` | 90-91, 126-127 |
| Bug | Callee closes caller's DB session | `document_service.py` | 95 |
| Bug | Mutable `default=[]` on ARRAY columns | `models/document.py` | 92, 129 |
| Bug | Timestamp type mismatch (str vs datetime) | `document_service.py` | 202-204 |
| Design | HTML templating mixed into router | `routers/documents.py` | entire file |
| Design | Duplicated dependency-check logic | `document_service.py` | 177-194, 225-243 |
| Design | Hardcoded member list in multiple places | `documents.py`, `document_service.py` | 16, 129, 75-79 |
| Design | `async def` routes blocking event loop on DB | `routers/documents.py` | all routes |
| Security | XSS via unescaped name interpolation | `routers/documents.py` | 38, 56, 200 |
| Noise | Debug prints in production paths | `routers/documents.py` | 98, 115, 128 |
| Performance | N+1 queries in `summary()` | `routers/documents.py` | 139-145 |
| Performance | No `pool_pre_ping` on DB engine | `database.py` | 13 |
