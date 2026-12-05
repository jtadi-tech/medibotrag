# MediBot

Secure, role-based medical knowledge assistant. Phase 1 delivers the application foundation and UI only.

## Current phase

Phase 1 — project foundation and UI:

- FastAPI application
- Jinja2 templates with HTMX partials
- Login page and chat workspace
- Mock user and placeholder conversations
- No PostgreSQL, authentication, RAG, or Qdrant

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000/login](http://127.0.0.1:8000/login).

Submitting the login form currently skips credential checks and opens the chat demo.

## Tests

```bash
pytest
```

## Docker

```bash
docker compose up --build
```

## Technology choices

Rationale for the stack, libraries, and what is intentionally *not* used is documented in [docs/technology-stack.md](docs/technology-stack.md).
