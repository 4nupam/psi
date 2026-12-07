# Implementation Plan

Development proceeds incrementally across small, independently verifiable milestones. No milestone is marked complete until its tests pass and documentation (`CHECKLIST.md`, `PROGRESS.md`, `README.md`) is updated.

---

## Target Repository Structure

```text
psi/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── core/               # config, db, security, deps, exceptions, logging, rate_limit
│   │   ├── modules/
│   │   │   ├── auth/           # org + user registration, login, JWT
│   │   │   ├── documents/      # PDF upload, validator, private storage, CRUD
│   │   │   ├── jobs/           # durable processing job queue & repository
│   │   │   ├── ingestion/      # PyMuPDF extractor, page-aware chunker, BGE embedder
│   │   │   ├── retrieval/      # tenant-scoped vector + FTS + RRF + rerank
│   │   │   ├── ai/             # Gemini provider, query understanding, decomposition, answer gen, citation validator
│   │   │   ├── decision_engine/# Laya System 1 provider, predicate evaluator, concurrent runner, aggregator
│   │   │   ├── assistants/     # token generation/encryption, CRUD, embed snippets
│   │   │   ├── public/         # unauthenticated visitor assistant API
│   │   │   └── usage/          # usage_logs & dashboard metrics
│   │   ├── main.py             # FastAPI app factory
│   │   └── worker.py           # Durable background job worker
│   ├── scripts/
│   │   └── seed_demo_data.py   # Generates 2 orgs + 3 PDFs each + sample test questions
│   ├── tests/
│   │   ├── unit/
│   │   └── integration/
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── alembic.ini
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── (auth)/login/
│   │   │   ├── (auth)/register/
│   │   │   ├── dashboard/
│   │   │   │   ├── page.tsx
│   │   │   │   ├── knowledge-base/page.tsx
│   │   │   │   └── assistant/page.tsx
│   │   │   ├── assistant/[token]/page.tsx
│   │   │   ├── embed/[token]/page.tsx
│   │   │   └── demo/external-embed/page.tsx
│   │   ├── components/
│   │   ├── lib/
│   │   └── types/
│   ├── Dockerfile
│   ├── package.json
│   └── tsconfig.json
├── examples/
│   └── external_embed_demo.html
├── sample_data/
│   └── test_questions.json
├── docs/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## Milestones

### Milestone 1 — Phase 2: Foundation & Database Schema
- **Goal**: Initialize repo skeleton, Docker Compose, FastAPI app, Next.js strict-TS app, PostgreSQL + `pgvector` + RLS setup, SQLAlchemy 2.x models, and Alembic initial migration.
- **Files/Modules**: `.gitignore`, `.env.example`, `docker-compose.yml`, `backend/pyproject.toml`, `backend/app/core/*`, `backend/alembic/*`, `frontend/package.json`.
- **Dependencies**: Phase 1 Architecture approval; PostgreSQL 16 + `pgvector` available locally.
- **Acceptance Criteria**:
  - `GET /health` and `GET /ready` return HTTP `200` verifying PostgreSQL + `pgvector`.
  - Alembic upgrades cleanly to head; all tables, indexes (`hnsw`, `gin`), and RLS policies exist.
  - Next.js app builds (`npm run typecheck`) cleanly.
- **Testing**: `pytest tests/integration/test_health.py`, `alembic upgrade head`, `npm run typecheck`.

### Milestone 2 — Phase 3: Authentication & Multi-Tenancy
- **Goal**: Implement organization registration, user login/logout, `/auth/me`, JWT dependency, tenant context binding (`set_config`), and initial tenant isolation enforcement.
- **Files/Modules**: `backend/app/modules/auth/*`, `backend/app/core/security.py`, `backend/app/core/deps.py`.
- **Dependencies**: Milestone 1.
- **Acceptance Criteria**:
  - Register creates Org + Admin User atomically.
  - Passwords hashed with Argon2id; JWT includes `org_id` + `token_type="admin_access"`.
  - Protected routes reject missing/invalid/assistant tokens with `401/403`.
- **Testing**: `tests/integration/test_auth.py`, initial cross-tenant auth tests.

### Milestone 3 — Phase 4: Knowledge Base, PDF Validation & Ingestion Worker
- **Goal**: Implement PDF upload with mandatory limits (`<=10` docs/org, `<=20` pages/PDF, `<=10` MB), magic-byte & PyMuPDF validation, private storage, durable job table, worker process, page-aware chunking, and SentenceTransformers (`BAAI/bge-small-en-v1.5`) indexing into `pgvector`.
- **Files/Modules**: `backend/app/modules/documents/*`, `backend/app/modules/jobs/*`, `backend/app/modules/ingestion/*`, `backend/app/worker.py`.
- **Dependencies**: Milestone 2.
- **Acceptance Criteria**:
  - Valid PDF uploads transition `queued -> processing -> indexed`; failed PDFs never pollute search.
  - Deleting a document removes DB rows, chunks, and private disk file cleanly.
  - All limit & error cases return exact meaningful codes (`400`, `409`, `413`, `422`).
- **Testing**: `tests/unit/test_pdf_validation.py`, `tests/unit/test_chunker.py`, `tests/integration/test_documents.py`, `tests/integration/test_jobs.py`.

### Milestone 4 — Phase 5A: Hybrid Retrieval & Laya System 1 Decision Engine
- **Goal**: Implement tenant-filtered hybrid retrieval (`pgvector` HNSW + FTS `tsvector` + RRF + deduplication) and the System 1 decision engine using `laya` (`Choice`, `Noul`/Boolean, `Score`), `PolicyPredicateEvaluator`, concurrent runner, and deterministic `DecisionAggregator`.
- **Files/Modules**: `backend/app/modules/retrieval/*`, `backend/app/modules/decision_engine/*`.
- **Dependencies**: Milestone 3.
- **Acceptance Criteria**:
  - Retrieval returns only indexed chunks owned by `organization_id` with exact `document_name` and `page_number`.
  - Laya evaluates `Choice`, `Noul`, and `Score` decisions; independent tasks run concurrently.
  - Missing policy evidence or abstention produces `indeterminate` + `needs_human_review`.
- **Testing**: `tests/integration/test_retrieval.py`, `tests/unit/test_decision_engine.py`, `tests/unit/test_aggregator.py`.

### Milestone 5 — Phase 5B: Gemini AI Orchestration, Assistant APIs & Tenant Isolation Suite
- **Goal**: Implement Gemini LLM provider (`google-genai` structured outputs), query understanding, evidence-driven decomposition, grounded answer synthesis, citation validation, assistant CRUD + token rotation + embed snippets, public visitor APIs with rate limiting, and usage logging.
- **Files/Modules**: `backend/app/modules/ai/*`, `backend/app/modules/assistants/*`, `backend/app/modules/public/*`, `backend/app/modules/usage/*`.
- **Dependencies**: Milestone 4.
- **Acceptance Criteria**:
  - Multi-condition & multi-decision questions flow end-to-end: `Question -> Retrieval -> LLM Plan -> Laya System 1 -> Aggregator -> Grounded Answer + Validated Citations`.
  - Unknown questions return `insufficient_information` with zero fabricated citations.
  - `tests/integration/test_tenant_isolation.py` proves zero leakage between Org A and Org B.
- **Testing**: `tests/unit/test_orchestrator.py`, `tests/unit/test_citation_validator.py`, `tests/integration/test_assistants.py`, `tests/integration/test_public_assistant.py`, `tests/integration/test_tenant_isolation.py`, `tests/integration/test_error_handling.py`.

### Milestone 6 — Phase 6: Next.js Frontend, Framer Motion UX & Iframe Embed Demo
- **Goal**: Build all 11 required UI screens with strict TypeScript, Tailwind CSS, React Hook Form + Zod, TanStack Query, Lucide icons, and meaningful Framer Motion transitions respecting `prefers-reduced-motion`.
- **Files/Modules**: `frontend/src/*`, `examples/external_embed_demo.html`.
- **Dependencies**: Milestone 5.
- **Acceptance Criteria**:
  - Registration, login, protected dashboard overview, drag-and-drop PDF upload with real polling progress, assistant URL + token regeneration + embed code copy, public chat `/assistant/[token]`, minimal `/embed/[token]`, and `/demo/external-embed` all work end-to-end.
- **Testing**: `npm run typecheck`, `npm run lint`, `npm run build`, frontend component tests.

### Milestone 7 — Phase 7 & 8: Sample Data, 10+ QA Scenarios, E2E Verification & Demo Script
- **Goal**: Seed 2 realistic organizations (3 multi-page PDFs each), execute & verify all 10+ test questions (direct, policy, procedural, >=2 multi-condition, >=1 multi-decision, comparison, unknown), run full test suite, finalize documentation and 8–15 min demo walkthrough script.
- **Files/Modules**: `backend/scripts/seed_demo_data.py`, `sample_data/*`, `tests/integration/test_qa_scenarios.py`, `docs/DEMO_SCRIPT.md`.
- **Dependencies**: Milestone 6.
- **Acceptance Criteria**:
  - All unit, integration, tenant-isolation, and frontend tests pass.
  - Full E2E flow verified in browser & API.
  - All docs synchronized and `CHECKLIST.md` accurate.
