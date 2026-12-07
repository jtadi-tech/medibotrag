# MediBot

MediBot is a secure, role-based medical knowledge assistant built with retrieval-augmented generation (RAG). Users in clinical and administrative roles ask questions about documents they are authorized to access; the backend enforces that access **before** retrieved content is passed to an LLM.

**Implementation status:** Phases 1–7 + optional **local LLM answers** (Ollama). Chat runs hybrid retrieval, then drafts a grounded reply from chunks when `LLM_PROVIDER=ollama`; otherwise shows excerpts/SQL/outcome messages. Conversation list/history UI still uses Phase 1 fixtures.

| Phase | Scope |
|-------|--------|
| 1–4 | UI, auth, RBAC, admin upload |
| 5 | Docling parse → normalize → chunk → embed → Qdrant |
| 6 | `POST /api/retrieval/query` + chat retrieval (RBAC filters, clear empty/denied messages) |
| 7 | Hybrid dense + BM25/FTS, cross-encoder rerank (optional), hierarchical chunking, template SQL RAG |
| Later | LLM synthesis, accuracy tuning |

---

## Prerequisites

| Requirement | Notes |
|-------------|--------|
| **Python 3.12+** | Recommended; 3.11+ should work |
| **pip** | For installing `requirements.txt` |
| **Optional: Docker** | For containerized runs (`docker compose`) |
| **Optional: PostgreSQL** | Required starting Phase 2 (not needed for Phase 1) |

---

## Quick start

```bash
git clone <repository-url>
cd MedibotRag

python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000/login](http://127.0.0.1:8000/login).

- Submitting the login form opens the chat UI (**credentials are not verified** in Phase 1).
- You can also open [http://127.0.0.1:8000/chat](http://127.0.0.1:8000/chat) directly.

---

## Usage

| Action | How |
|--------|-----|
| Sign in (demo) | Use the login form — any email/password redirects to chat |
| Browse conversations | Sidebar history (HTMX loads workspace) |
| New conversation | **New conversation** button — empty workspace |
| Send a message | Composer at bottom — placeholder assistant reply |
| Expand sources | **N sources** under assistant messages |
| Collapse sidebar | Toggle on desktop; menu overlay on small screens |
| Log out | Profile area — redirects to login (no session yet) |
| Health check | `GET /health` → `{"status":"ok"}` |

---

## Tests

```bash
pytest
```

Integration tests cover login/chat pages, static assets, and HTMX endpoints.

---

## Docker

```bash
docker compose up --build
```

Application listens on [http://127.0.0.1:8000](http://127.0.0.1:8000).

### Database (Phase 2 Stage 1+)

Start PostgreSQL only:

```bash
docker compose up -d db
```

Install dependencies, set `DATABASE_URL` in `.env` (see `.env.example`), then apply migrations:

```bash
pip install -r requirements.txt
alembic upgrade head
```

Verify tables:

```bash
docker compose exec db psql -U medibot -d medibot -c "\dt"
```

Optional: run Postgres-backed tests after migrating:

```bash
pytest tests/integration/test_database_schema.py
```

### Development user seed (Phase 2 Stage 2)

After migrations, set `SEED_DEV_USER_PASSWORD` in `.env` (never commit a real password), then:

```bash
python -m app.db
```

This prunes stray `@test.local` and non-canonical `@medibot.local` users (unless `SEED_DEV_PRUNE_EXTRANEOUS=false`), then ensures one shared-password login per role:

| Email | Role |
|-------|------|
| `admin@medibot.local` | admin |
| `doctor@medibot.local` | doctor |
| `nurse@medibot.local` | nurse |
| `billing@medibot.local` | billing_executive |
| `technician@medibot.local` | technician |

Re-running the command does not create duplicate users for the same email.

### Document ingestion (Phase 5)

After `alembic upgrade head`, start Postgres and Qdrant (`docker compose up -d db qdrant`), then run the app with `INGESTION_WORKER_ENABLED=true` (default). On `/admin`, upload a PDF/DOCX, then **Start ingestion**. Parsed content is stored in PostgreSQL, chunks in `document_chunks`, vectors in Qdrant; originals stay under `DOCUMENT_UPLOAD_DIR`. For local dev without OpenAI, use `EMBEDDING_PROVIDER=deterministic` (default in `.env.example`).

The web app still runs without a database for Phase 1 UI; routes do not use PostgreSQL for login until Stage 5.

**Phase 2 Stage 5:** Sign in at `/login` (seeded user), `/chat` and `/htmx/*` require a session; HTMX and the composer send `X-CSRF-Token`. Conversation content is still fixture data.

```bash
# Example (after seed + migrations)
curl -i -c /tmp/cookies.txt -X POST http://127.0.0.1:8000/api/auth/login \
  -d "email=admin@medibot.local" -d "password=$SEED_DEV_USER_PASSWORD"
curl -b /tmp/cookies.txt http://127.0.0.1:8000/api/auth/me
```

---

## Project layout

```text
├── app/                    # Application code
├── docs/                   # Architecture and decision records
├── tests/                  # pytest suites
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

---

## Documentation

| Document | Purpose |
|----------|---------|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Current system architecture and implementation |
| [docs/ARCHITECTURE_DECISIONS.md](docs/ARCHITECTURE_DECISIONS.md) | Reasoning, tradeoffs, open questions, and ADRs |
| [docs/technology-stack.md](docs/technology-stack.md) | Why each library and stack component was chosen |
| [docs/RETRIEVAL_KNOWN_ISSUES.md](docs/RETRIEVAL_KNOWN_ISSUES.md) | Living log of retrieval/chat issues (symptoms, causes, fixes in progress) |

---

## Incremental implementation phases

Work proceeds in phases (foundation → database → auth → `UserContext` → RBAC → RAG). Phase 1 is complete in code; later phases start only after review and approval.

---

## Security note (Phase 1)

The login and logout flows are **UI placeholders**. There are no sessions, cookies, password checks, or protected routes. Do not treat this build as suitable for production or real clinical data.