# Partida

**Document tracker for families relocating to Portugal.**  
Track every visa document across your household, invite family members, and stay on pace for your consulate appointment.

Live at [partida.me](https://partida.me) · Dev at [dev.partida.me](https://dev.partida.me)

---

## Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI + Python 3.11 |
| Frontend | HTMX + Jinja2 + Tailwind |
| Database | PostgreSQL via SQLAlchemy (async) |
| Auth | Firebase Auth (Google + email/password) |
| Email | Resend |
| Deploy | Railway + Docker |

---

## Project Structure

```
partida/
├── backend/
│   └── app/
│       ├── core/           # config, firebase init
│       ├── models/         # SQLAlchemy models
│       ├── routers/        # FastAPI route handlers
│       ├── schemas/        # Pydantic request/response models
│       ├── services/       # DB logic, email sending
│       └── main.py         # app entrypoint, routers, exception handlers
├── frontend/
│   ├── static/
│   │   ├── css/styles.css
│   │   └── js/app.js
│   └── templates/
│       ├── base.html           # dashboard shell
│       ├── components/         # reusable macros (status badge, doc row)
│       ├── fragments/          # HTMX partial responses
│       └── pages/              # full page templates (login, signup, onboarding…)
├── blog/                   # technical writeups
├── Dockerfile
└── railway.toml
```

---

## Local Development

### Prerequisites

- Python 3.11+
- PostgreSQL
- A Firebase project (for auth)
- A Resend account (for email)

### Setup

```bash
# Clone the repo
git clone https://github.com/ausbernard/partida.git
cd partida

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Copy and fill in environment variables
cp backend/.env.example backend/.env.dev
```

### Environment Variables

Create `backend/.env.dev` with the following:

```env
# Database
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/partida

# Firebase (server-side service account — full JSON blob as a string)
FIREBASE_CREDENTIALS_JSON='{...}'

# Firebase (client-side public config)
FIREBASE_API_KEY=
FIREBASE_AUTH_DOMAIN=
FIREBASE_PROJECT_ID=
FIREBASE_STORAGE_BUCKET=
FIREBASE_MESSAGING_SENDER_ID=
FIREBASE_APP_ID=

# App
ENVIRONMENT=development
APP_BASE_URL=http://localhost:8000

# Email (Resend)
RESEND_API_KEY=
EMAIL_FROM=onboarding@resend.dev
FEEDBACK_EMAIL=your@email.com
```

### Run

```bash
cd backend
alembic upgrade head       # run migrations
uvicorn app.main:app --reload --port 8000
```

App runs at `http://localhost:8000`.

---

## Deployment

Deployed on Railway via Docker. The start command runs migrations then starts the server:

```
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

### Railway Environment Variables

Set the same variables as above in Railway → Service → Variables, with production values:

```
ENVIRONMENT=production
SESSION_COOKIE_SECURE=true
APP_BASE_URL=https://partida.me
EMAIL_FROM=hello@partida.me
FEEDBACK_EMAIL=hello@partida.me
```

---

## Key Concepts

**Household** — the top-level unit. One admin creates it during onboarding, invites family members via email link.

**Members** — each person in the household tracks their own personal documents plus shared household documents.

**Document status** — each document moves through: `not_started` → `in_progress` → `uploaded` → `submitted` → `finished`.

**Pace** — based on days until the consulate appointment, the app calculates whether each member (and the household as a whole) is on track, behind, or at risk.

---

## Blog

Technical writeups from building Partida live in `/blog`:

- [One Dict to Rule Them All](blog/doc-registry-single-source-of-truth.md) — refactoring to a single document registry
- [The Firebase Auth Race Condition That Bites Every SPA](blog/firebase-auth-race-condition.md) — the redirect/onAuthStateChanged timing problem and how we fixed it
