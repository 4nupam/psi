# AI Knowledge & Decision Assistant (DecisionKB)

A production-oriented multi-tenant SaaS MVP that enables organizations to upload internal PDF knowledge bases, index page-level content into PostgreSQL + `pgvector`, and publish secure, iframe-embeddable AI assistants powered by **Google Gemini (LLM)**, **Hybrid RAG (`pgvector` + PostgreSQL FTS)**, **Laya (System 1 Decision Models)**, and **deterministic application logic**.

> **Status**: All engineering milestones (Phases 1–8) complete and verified (`31/31` backend tests, `ruff`, strict TypeScript `typecheck`, ESLint, and Next.js production build passing). Ready for demo video recording & GitHub push.

---

## Key Features

- **Multi-Tenant Organization Isolation**: Organization-scoped SQL queries, private per-organization PDF storage (`org_<uuid>/<doc_uuid>.pdf`), PostgreSQL Row-Level Security (RLS), and cross-tenant isolation tests (`test_tenant_isolation.py`).
- **Knowledge Base & Durable Ingestion**: Drag-and-drop PDF upload enforcing mandatory limits (`<= 10` PDFs/org, `<= 20` pages/PDF, `<= 10 MB`/PDF), MIME + `%PDF-` + PyMuPDF validation, SHA-256 duplicate detection, durable `document_processing_jobs` worker (`FOR UPDATE SKIP LOCKED`), page-aware chunking, and `BAAI/bge-small-en-v1.5` (384-d) embeddings in `pgvector`.
- **Hybrid Retrieval**: Cosine vector search (`pgvector` HNSW) + PostgreSQL Full-Text Search (`tsvector` GIN) fused via Reciprocal Rank Fusion (RRF), Jaccard deduplication, and relevance threshold gating.
- **Collaborative AI + System 1 Decision Pipeline**:
  - **Google Gemini (`google-genai`)**: Understands visitor queries, extracts visitor facts, decomposes policy rules into independent structured decisions backed by retrieved chunks, and synthesizes grounded responses.
  - **Laya (`laya 0.5.12` `typed-decisions`)**: Non-autoregressive System 1 model executing typed **Choice**, **Noul (Boolean)**, and **Score** evaluations with calibrated confidence and abstention flags behind a swappable `System1DecisionProvider` interface (also supporting `TypeSafeJevProvider`).
  - **Deterministic Application Logic**: Evaluates exact policy-derived numeric/set predicates (`evaluate_numeric_predicate`), executes independent checks concurrently via `asyncio.gather`, aggregates outcomes (`DecisionAggregator` with disqualifier overrides and `indeterminate` handling), and validates every citation (`validate_citations`) so fabricated citations or unsupported claims are prevented.
- **Secure Assistant URLs & Iframe Embedding**: Cryptographic random tokens (`ast_...`) validated server-side via SHA-256 hash lookup (`token_encrypted` via Fernet for dashboard display), instant token rotation, minimal `/embed/[token]` route (`frame-ancestors *`), and external iframe demonstration pages.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript (strict mode), Tailwind CSS, Framer Motion (`reducedMotion="user"`), React Hook Form, Zod, TanStack Query, Lucide React |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x (async), Alembic, PyMuPDF (`pymupdf`), Argon2id (`pwdlib`), PyJWT, Cryptography (Fernet) |
| **Database** | PostgreSQL 16 + `pgvector` (HNSW cosine index + GIN `tsvector` index + Row-Level Security) |
| **AI & RAG** | Google Gemini API (`google-genai`), Sentence Transformers (`BAAI/bge-small-en-v1.5`), Laya System 1 (`laya` / `convaiinnovations/laya-typed-decisions`) |
| **Infra & QA** | Docker & Docker Compose, pytest, httpx, Ruff, TypeScript compiler, ESLint |

---

## Architecture Overview

```mermaid
flowchart LR
    Visitor["Visitor / External Iframe"] --> FE["Next.js App Router (:3000)"]
    Admin["Organization Admin"] --> FE
    FE --> API["FastAPI Modular Monolith (:8000)"]
    API --> PG[("PostgreSQL 16 + pgvector + RLS")]
    API --> RET["Hybrid Retrieval (Vector + FTS + RRF)"]
    API --> LLM["Gemini LLM (Understand / Decompose / Synthesize)"]
    API --> SYS1["Laya System 1 Engine (Choice / Noul / Score)"]
    API --> LOGIC["Deterministic Predicate + Aggregator + Citation Validator"]
    Worker["Durable Ingestion Worker"] --> PG
    Worker --> Storage[("Private PDF Storage")]
```

---

## Directory Structure

```text
psi/
├── backend/
│   ├── alembic/                  # Database migrations (0001_initial_schema)
│   ├── app/
│   │   ├── core/                 # config, db, security, deps, exceptions, logging, rate_limit
│   │   ├── db/                   # SQLAlchemy 2.x ORM models
│   │   ├── modules/
│   │   │   ├── auth/             # org + admin registration, login/logout, /me
│   │   │   ├── documents/        # PDF validator, private storage, CRUD
│   │   │   ├── jobs/             # durable FOR UPDATE SKIP LOCKED queue
│   │   │   ├── ingestion/        # PyMuPDF extractor, page-aware chunker, BGE embedder
│   │   │   ├── retrieval/        # tenant-scoped vector + FTS + RRF service
│   │   │   ├── decision_engine/  # Laya System 1 provider, predicates, concurrent runner, aggregator
│   │   │   ├── ai/               # Gemini provider, orchestrator, citation validator
│   │   │   ├── assistants/       # opaque token CRUD, rotation, iframe/JS embed codes
│   │   │   ├── public/           # unauthenticated visitor chat & /api/ask
│   │   │   └── usage/            # usage telemetry & dashboard aggregation
│   │   ├── main.py               # FastAPI app factory
│   │   └── worker.py             # Standalone durable background worker
│   ├── scripts/seed_demo_data.py # Seeds 2 orgs, 6 multi-page PDFs & assistants
│   └── tests/                    # Unit & integration tests (31 tests)
├── frontend/
│   └── src/
│       ├── app/                  # Register, Login, Dashboard, KB, Assistant, Public Chat, Embed, Demo
│       ├── components/           # Reusable UI, DashboardShell, VisitorChatPanel
│       ├── lib/                  # Typed API client, XHR upload progress, Auth hook
│       └── types/                # Strict TypeScript API interfaces
├── sample_data/
│   ├── pdfs/                     # Generated sample PDFs (apex/ & novacare/)
│   └── test_questions.json       # 12 curated verification questions
├── examples/
│   └── external_embed_demo.html  # Standalone third-party iframe HTML demo
├── docs/                         # Complete architecture, DB, AI, security, API & demo docs
├── docker-compose.yml
├── .env.example
└── .gitignore
```

---

## Documentation Index

- [System Architecture](file:///Users/anupam/Desktop/psi/docs/ARCHITECTURE.md)
- [AI & System 1 Decision Architecture](file:///Users/anupam/Desktop/psi/docs/AI_ARCHITECTURE.md)
- [Database Design](file:///Users/anupam/Desktop/psi/docs/DATABASE_DESIGN.md)
- [API Reference](file:///Users/anupam/Desktop/psi/docs/API_REFERENCE.md)
- [Security Architecture](file:///Users/anupam/Desktop/psi/docs/SECURITY.md)
- [Requirements Traceability Matrix](file:///Users/anupam/Desktop/psi/docs/REQUIREMENTS_TRACEABILITY.md)
- [Implementation Plan](file:///Users/anupam/Desktop/psi/docs/IMPLEMENTATION_PLAN.md)
- [Demo Video Script](file:///Users/anupam/Desktop/psi/docs/DEMO_SCRIPT.md)
- [Master Checklist](file:///Users/anupam/Desktop/psi/docs/CHECKLIST.md)
- [Progress Log](file:///Users/anupam/Desktop/psi/docs/PROGRESS.md)

---

## Prerequisites & Local Setup

### Prerequisites
- Python **3.12+** (required by `laya >= 0.5.12`)
- Node.js **20+** / npm **10+**
- PostgreSQL **16+** with `pgvector` extension (or Docker + Docker Compose)
- `GEMINI_API_KEY` (Google AI Studio / Gemini API)

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env and set JWT_SECRET_KEY, TOKEN_ENCRYPTION_KEY, and GEMINI_API_KEY
```

### 2. Local Native Setup (Without Docker)
1. **Databases & Extensions**:
   ```bash
   createdb -O postgres psi_assistant
   createdb -O postgres psi_assistant_test
   psql -d psi_assistant -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pgcrypto;"
   psql -d psi_assistant_test -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pgcrypto;"
   ```
2. **Backend API & Migrations**:
   ```bash
   cd backend
   python3.12 -m venv .venv
   .venv/bin/pip install -e ".[dev]"
   .venv/bin/alembic upgrade head
   .venv/bin/uvicorn app.main:app --reload --port 8000
   ```
3. **Durable Ingestion Worker** (separate terminal):
   ```bash
   cd backend
   .venv/bin/python -m app.worker
   ```
4. **Seed Sample Organizations & PDFs** (2 orgs x 3 PDFs + real embeddings):
   ```bash
   cd backend
   .venv/bin/python -m scripts.seed_demo_data
   ```
   Demo admin accounts seeded:
   - **Apex University**: `admin@apex.edu` / `ApexPassword123!`
   - **NovaCare Health**: `admin@novacare.com` / `NovaPassword123!`
5. **Frontend Startup**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:3000`.

### 3. Docker Compose Setup
```bash
cp .env.example .env
docker compose up --build
```
Services: Frontend (`http://localhost:3000`), Backend API (`http://localhost:8000`), Durable Worker, PostgreSQL + pgvector (`localhost:5432`).

### 4. Testing & Verification Commands
```bash
# Backend lint & complete test suite (runs against TEST_DATABASE_URL)
cd backend
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/psi_assistant_test .venv/bin/alembic upgrade head
.venv/bin/ruff check app tests scripts
.venv/bin/pytest -v

# Frontend typecheck, lint & production build
cd frontend
npm run typecheck
npm run lint
npm run build
```

---

## Major API Endpoints Overview

- **Auth**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`
- **Dashboard & Usage**: `GET /api/v1/dashboard`, `GET /api/v1/usage`
- **Knowledge Base**: `POST /api/v1/documents/upload`, `GET /api/v1/documents`, `GET /api/v1/documents/{id}`, `DELETE /api/v1/documents/{id}`, `GET /api/v1/jobs/{job_id}`
- **Assistants & Embeds**: `POST /api/v1/assistants`, `GET /api/v1/assistants`, `GET /api/v1/assistants/{id}`, `POST /api/v1/assistants/{id}/regenerate-token`, `GET /api/v1/assistants/{id}/embed`
- **Public Visitor**: `GET /api/v1/public/assistants/{token}`, `POST /api/v1/public/assistants/{token}/ask`, `POST /api/ask`
- **Health**: `GET /health`, `GET /ready`

*(Full schemas and error codes are documented in [API_REFERENCE.md](file:///Users/anupam/Desktop/psi/docs/API_REFERENCE.md).)*

---

## Known Limitations & Production Improvements

1. **In-Memory Rate Limiter**: Replace `SlidingWindowRateLimiter` with a Redis-backed limiter when scaling FastAPI horizontally across multiple replicas.
2. **Local Disk Storage**: Swap `LocalFileStorage` with an `S3StorageBackend` implementing `FileStorage` for stateless cloud deployments.
3. **Scanned / Image-Only PDFs**: MVP validates and rejects PDFs without an extractable text layer; future versions can add OCR pre-processing.
4. **Fine-Tuned Tenant System 1 Calibration**: `laya` supports `agent.fit()` / calibration heads per domain; future work can collect human-reviewed feedback to calibrate per-organization System 1 thresholds.
