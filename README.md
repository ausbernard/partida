# 🏗️ Architectural Decisions  

## Core Architecture
This is a **server-side rendered** application using **HTMX** for dynamic updates - meaning the server returns HTML fragments that HTMX swaps into the page, rather than returning JSON for a JavaScript frontend to handle.

## 🧩 Core Entities 

### 1. Router Setup
```python
router = APIRouter()
```

This defines routes that will be mounted to the main FastAPI app.

### 2. Main Endpoints
`/members/{id}/documents` - Returns document rows for specific family member
- called when switching between family member tabs
- splits documents into "personal" and "shared" sections
- return html fragments that htmx injects into the page

`/documents/{id}/status` - Updates a document's status
- Uses PUT request (for updates)
- Returns just the updated status badge HTML
- Handles dependency errors (if a document depends on another)

`summary` - Main dashboard view
- shows overall progress bar
- member stat cards
- Complete document overview table
- auto refreshes every 10 seconds via htmx

`/members/add` - Adds a member to our database
- Uses PUT request (for adding members to database)

## 🗄️ Database Design 
**Database**
- AlchemySQL

**Data Model**
The core entities we are tracking are:  

- 👨‍👩‍👧‍👦 **Family Members**  
- 📄 **Documents**  
- 🔗 The **relationship** between them  

Documents have two types:
- personal: belongs to one family member (`family_member_id` field)
- shared: belongs to the entire family (`family_members` field)
  

Each document has:
- `id`, `title`, `status`
- `depends_on` - list of document IDs that must be completed first   
- `status` values - `not_started`, `in_progress`, `blocked`, `finished`

Everything in the system revolves around who a document belongs to and how its status is managed.

---

## How it All Flows
1. User loads page → `/summary` loads dashboard

1. Click member tab → `/members/{id}/documents` loads that member's docs

1. Click status badge → Dropdown appears

1. Select new status → PUT to `/documents/{id}/status` → Updates just that badge

1. Every 10s → `/summary` refreshes automatically

1. User clicks the pen icon to edit the Users name → PUT to `/members/add` → Updates that users name from general "primary" to name set.

### 👤 Personal Documents Example  

Each family member has their own document record and independent status:

```json
"personal_documents": [
  {
    "id": 101,
    "title": "Passport",
    "family_member_id": "primary",
    "status": "finished"
  },
  {
    "id": 102,
    "title": "Passport",
    "family_member_id": "spouse",
    "status": "not_started"
  }
  // ... more information
]
```

## 📚 Learning Logs  
### 🧠 Session Summary -- 22.2.2026
**Immigration Document Tracker – In-Memory Phase**

---

### ✅ What We Accomplished Today  

#### 🗂️ Core Data Structures  
- Created separate dictionaries for `personal_documents` and `family_documents`  
- Built a lookup index `doc_lookup` for **O(1)** access by `(family_member_id, title)`  
- Defined clear schemas with Pydantic models and Enums for status/family members  
- Added metadata fields (`created_at`, `local_save_dir`) for future features  

---

#### ⚙️ Key Functions Implemented  


**`update_document_status`** – Comprehensive logic including:  
- Input validation with Pydantic  
- Document existence verification across both databases  
- Member access control (personal vs shared documents)  
- Dependency enforcement — prevents marking `"finished"` if dependencies aren't met  
- Clear error messages with HTTP status codes  

**`list_documents`**  
- Combines personal and family documents for a member  
- Sorted by ID  

---

### 🏗️ Design Decisions Made  

- Two-table approach (personal vs family documents) for cleaner data modeling  
- Secondary index for fast lookups (trading write complexity for read speed)  
- Dependency tracking via `depends_on` lists of document IDs  
- Consistent return structure with status codes for future API integration  
- Fixed family structure (`primary`, `spouse`, `child_1`, `child_2`) to focus on core logic  

---

### 💡 Key Learning Moments  

- Why exception handling needs to be specific (`ValidationError` vs generic `Exception`)  
- How to model shared vs individual documents  
- The complexity that clean data models introduce (checking two dictionaries for dependencies)  
- Building helper functions (`get_document_status`) to manage cross-database queries  
- The importance of clear, specific error messages  

---

### 🚀 Next Logical Steps  

- Add dependency creation/management functions  
- Implement deadline tracking and notifications  
- Begin Week 2: More complex business logic  
- Prepare for Week 3: Translation to SQLAlchemy + Postgres  


