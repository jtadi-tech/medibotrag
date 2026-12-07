# Technology stack and rationale

This document records **why** MediBot uses each part of its stack. It reflects the agreed architecture for the full product; individual implementation phases may not install every component yet.

## Principles behind the choices

MediBot is a **security-sensitive, server-rendered** application: document access must be enforced on the backend before content reaches an LLM. The stack therefore favors:

- **Server-side rendering and sessions** instead of a thick client that holds identity or permissions.
- **A modular monolith** with clear layers, not microservices or a separate SPA framework for v1.
- **Boring, well-supported libraries** with strong Python ecosystem fit for FastAPI and PostgreSQL.

---

## Core application stack

| Component | Choice | Why |
|-----------|--------|-----|
| Backend | **Python + FastAPI** | Async-capable ASGI framework with dependency injection (ideal for `UserContext` and auth guards), automatic request validation via Pydantic, and a large ecosystem for Postgres, testing, and future RAG/LLM integrations. Keeps all authorization logic in one process before any retrieval or generation step. |
| HTML rendering | **Jinja2** | Mature, FastAPI-native template integration. Supports inheritance and partials for a consistent layout without shipping a JavaScript framework. Templates stay presentation-only; business rules do not belong in HTML. |
| Dynamic UI updates | **HTMX** | Adds partial page updates (conversation switch, message append) with plain HTML responses from FastAPI. Avoids React/Vite complexity while keeping interactions smooth. Fits cookie-based, server-session auth because requests are normal browser navigations and form posts. |
| Styling | **Plain CSS** | Full control over a minimal healthcare SaaS look without Tailwind or a component library lock-in. One stylesheet, predictable specificity, no build step for styles in Phase 1. |
| Icons | **Lucide** | Consistent stroke icons; lightweight SVG usage from CDN in Phase 1. Matches the clean clinical UI without bundling an icon font. |
| Extra client behavior | **Vanilla JavaScript** | Small concerns only (sidebar collapse, textarea autogrow, icon hydration after HTMX swaps). No state management framework; session and identity remain server-side. |

---

## Data and persistence (Phases 2+)

| Component | Choice | Why |
|-----------|--------|-----|
| Database | **PostgreSQL** | Relational model fits users, sessions, and future document metadata and audit needs. Strong constraints, indexes, and mature hosting options. |
| ORM | **SQLAlchemy** | De facto Python ORM; works well with FastAPI and Alembic. Keeps data access out of route handlers via repositories/session patterns. |
| Migrations | **Alembic** | Versioned schema changes aligned with SQLAlchemy models; required for repeatable deploys and team increments. |

*Introduced in Phase 2 Stage 1 (SQLAlchemy, Alembic, psycopg). Authentication and session logic are not wired to routes yet.*

---

## Security stack (Phases 2–4+)

| Component | Choice | Why |
|-----------|--------|-----|
| Password hashing | **Argon2id** | Current OWASP recommendation for password storage; resistant to GPU cracking compared to older algorithms. |
| Sessions | **Server-side sessions in PostgreSQL** | Session token stored as hash only; revocation and expiry enforced on every request. Aligns with “never trust the frontend for identity or role.” |
| Browser auth | **HttpOnly cookies** | Keeps tokens out of JavaScript and reduces XSS token theft. `SameSite=Lax` balances CSRF risk and normal navigation. `Secure` in HTTPS production. |
| CSRF | **Token validation on state-changing requests** | Required for cookie-based auth and HTMX POSTs; planned for Phase 3+ alongside real login. |

*Phase 1 login/logout are UI placeholders only—no cookies, hashing, or CSRF yet.*

---

## Document ingestion (Phase 5)

| Component | Choice | Why |
|-----------|--------|-----|
| Parsing | **Docling** | Structured PDF/DOCX extraction (headings, tables, provenance) before chunking. |
| Job queue | **PostgreSQL** (`document_ingestion_jobs`) | Durable lifecycle without Redis/Celery in the monolith. |
| Worker | **In-process poll + thread pool** | Keeps deployment simple; stale `processing` jobs are recovered on poll. |
| Normalized store | **PostgreSQL JSONB** (`document_extractions`) | One current extraction per document for reprocessing and future chunking. |

| Chunking | **Hierarchical in-app splitter** | Section-aware grouping from Docling `section_path`, optional section summary chunks, then size/overlap split. |
| Embeddings | **OpenAI API** or **deterministic (dev)** | OpenAI `text-embedding-3-small` in production; hash-based vectors locally without API keys. |
| Vector index | **Qdrant** | Dense chunk vectors + RBAC payload (`access_classification`, `department`, `document_id`). |
| Keyword index | **PostgreSQL `tsvector` (+ BM25 fallback)** | RBAC-filtered sparse search; fuses with dense via reciprocal rank fusion (RRF). |
| Reranking | **Cross-encoder (optional)** | `sentence-transformers` cross-encoder in production; deterministic order for local/tests (`RERANKER_PROVIDER`). |
| SQL RAG | **Allowlisted SQL templates** | Analytics queries over seeded `analytics_*` tables (no free-form NL→SQL LLM). |

LangChain is not required for the current ingestion path.

---

## Retrieval and vectors (later phases, not Phase 1)

| Component | Choice | Why |
|-----------|--------|-----|
| Vector store | **Qdrant** (planned) | Document embeddings and filtered retrieval behind backend authorization. Not introduced until RAG phase; filters must respect role/department from PostgreSQL, not the client. |

---

## Testing and operations

| Component | Choice | Why |
|-----------|--------|-----|
| Tests | **pytest** | Standard Python test runner; integrates with FastAPI `TestClient` (Starlette/httpx) for integration tests on routes and HTMX endpoints. |
| Containers | **Docker + docker-compose** | Reproducible runs for web (and later Postgres) without dictating a single cloud vendor. Phase 1 compose is web-only; database service joins in Phase 2. |
| Config | **Environment variables** (+ `pydantic-settings`) | Secrets and deployment-specific values stay out of code; typed settings reduce misconfiguration. |

---

## Phase 1 Python dependencies (`requirements.txt`)

| Package | Role |
|---------|------|
| `fastapi` | Application framework and routing |
| `uvicorn[standard]` | ASGI server for local dev and containers |
| `jinja2` | Template engine |
| `python-multipart` | Parsing login and chat form bodies |
| `pydantic-settings` | Loading `Settings` from `.env` |
| `httpx` | HTTP client used by FastAPI’s test client stack |
| `pytest` | Test runner |
| `sqlalchemy` | ORM and database connectivity (Phase 2+) |
| `alembic` | Schema migrations (Phase 2+) |
| `psycopg[binary]` | PostgreSQL driver for SQLAlchemy (Phase 2+) |
| `argon2-cffi` | Argon2id password hashing for seed data and auth (Phase 2 Stage 2+) |

Versions are pinned with compatible upper bounds to reduce surprise upgrades during incremental phases.

---

## CDN assets in Phase 1

| Asset | Source | Why (Phase 1) | Note |
|-------|--------|---------------|------|
| HTMX | unpkg | Fast setup, no frontend build pipeline | Can be vendored under `static/` later for offline or CSP tightening |
| Lucide | unpkg | Icons without npm/Vite | Same vendoring option |
| Source Sans 3 | Google Fonts | Readable clinical SaaS typography | Optional self-host later |

These are **presentation dependencies**, not Python packages. Whether to vendor them is an open product decision (documented in Phase 1 completion notes).

---

## Explicitly excluded (by design)

| Excluded | Reason |
|----------|--------|
| React, TypeScript, Vite | Unnecessary for server-rendered MediBot v1; would split auth and permission logic across client and server. |
| Streamlit | Oriented to dashboards/notebooks, not a multi-user RBAC web app with sessions and HTMX layouts. |
| Tailwind (and heavy CSS frameworks) | Agreed styling approach is custom CSS for a focused healthcare UI. |
| JWT-as-primary browser auth | Spec calls for server sessions + HttpOnly cookies so revocation and role changes apply on the next request without client token parsing. |

---

## How this document should evolve

When a new dependency is added (e.g. SQLAlchemy, Argon2, Qdrant client), add a row here with **why** it was needed and which phase introduced it. If a choice is reversed, keep the old entry briefly with a “superseded by” note so incremental git history stays understandable.