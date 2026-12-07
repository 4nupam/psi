# Master Project Checklist

> Rules: Never mark an item complete just because code was generated. Mark `[x]` only after implementation AND verification/testing.

## Phase 1 — Analysis & Architecture
- [x] Assignment PDF read completely (pages 1–5)
- [x] System 1 decision technology researched and verified (`laya 0.5.12` + `TypeSafe Jev` evaluated)
- [x] `docs/REQUIREMENTS_TRACEABILITY.md` created
- [x] `docs/ARCHITECTURE.md` created with Mermaid diagrams
- [x] `docs/DATABASE_DESIGN.md` created
- [x] `docs/AI_ARCHITECTURE.md` created
- [x] `docs/API_REFERENCE.md` created
- [x] `docs/SECURITY.md` created
- [x] `docs/IMPLEMENTATION_PLAN.md` created
- [x] `docs/PROGRESS.md`, `docs/CHECKLIST.md`, `README.md` initialized
- [x] Architecture approved by user

## Phase 2 — Foundation
- [x] Repository structure initialized (`backend/`, `frontend/`, `docs/`, `sample_data/`, `examples/`)
- [x] `.gitignore`, `.env.example`, `docker-compose.yml`, Dockerfiles created
- [x] PostgreSQL + `pgvector` verified and connected
- [x] SQLAlchemy 2.x models & RLS policies implemented
- [x] Alembic migrations created and verified (`upgrade head`)
- [x] FastAPI health & readiness endpoints (`/health`, `/ready`) verified
- [x] Next.js App Router + strict TypeScript + Tailwind + Framer Motion initialized

## Phase 3 — Authentication & Multi-Tenancy
- [x] Organization registration & admin user creation implemented
- [x] Login, logout, `/auth/me` with Argon2id + JWT implemented
- [x] Protected backend dependencies & tenant RLS context binding implemented
- [x] Auth & initial tenant-boundary tests passing

## Phase 4 — Knowledge Base & Ingestion Worker
- [x] PDF upload endpoint with mandatory limits (10 docs, 20 pages, 10 MB)
- [x] PDF validation (MIME, `%PDF-` signature, PyMuPDF parse, duplicate SHA-256)
- [x] Private PDF storage & safe document deletion/replacement
- [x] Durable `document_processing_jobs` queue + worker process (`SKIP LOCKED`)
- [x] PyMuPDF text extraction + page-aware chunking implemented
- [x] SentenceTransformers (`BAAI/bge-small-en-v1.5`) embeddings + `pgvector` indexing
- [x] PDF validation, chunker, document, and job tests passing

## Phase 5 — Retrieval, AI Orchestration & System 1 Decision Engine
- [x] Tenant-filtered hybrid retrieval (`pgvector` HNSW + FTS `tsvector` + RRF + dedup)
- [x] Gemini LLM provider abstraction (`google-genai` structured outputs + retries)
- [x] Question understanding, classification & evidence-driven decomposition
- [x] Laya System 1 provider (`Choice`, `Noul`/Boolean, `Score`) integrated
- [x] Deterministic `PolicyPredicateEvaluator` + concurrent decision runner
- [x] Deterministic `DecisionAggregator` (disqualifier, `indeterminate`/`abstain` handling)
- [x] Grounded answer generation & deterministic `CitationValidator`
- [x] Unknown-answer / insufficient-information handling (zero hallucinated citations)
- [x] Assistant CRUD, secure token generation/encryption, token regeneration & embed code
- [x] Public visitor endpoints (`/public/assistants/{token}`, `/ask`) + rate limiting + usage logs
- [x] `tests/integration/test_tenant_isolation.py` passing (2+ orgs verified)
- [x] Error handling tests passing (all mandatory failure modes)

## Phase 6 — Frontend SaaS Experience
- [x] Organization registration & login pages (RHF + Zod)
- [x] Protected dashboard overview with usage & quota cards
- [x] Knowledge base management & drag-and-drop PDF upload with real progress animations
- [x] Live document processing stage indicator via job polling
- [x] Assistant management, URL reveal, token regeneration & copy embed code UI
- [x] Public visitor chat (`/assistant/[token]`) with message, decision badge & citation animations
- [x] Embeddable iframe route (`/embed/[token]`) & external iframe demo page (`/demo/external-embed` + `examples/external_embed_demo.html`)
- [x] `prefers-reduced-motion` respected & responsive layout verified

## Phase 7 & 8 — Seed Data, QA Scenarios & Submission Readiness
- [x] At least 2 sample organizations seeded with 2–3 PDFs each (`Apex University` & `NovaCare Health`, 3 PDFs each)
- [x] 10+ test questions executed & verified (12 questions across direct, policy, procedural, 3 multi-condition/multi-decision, comparison, 2 unknown)
- [x] Full automated test suite passing (backend `pytest` 31/31 + `ruff` + frontend `typecheck`/`lint`/`build`)
- [x] `README.md` and all `docs/*.md` fully synchronized
- [x] Demo recording script (`docs/DEMO_SCRIPT.md`) prepared
- [ ] Demo video recorded (user screen recording using `docs/DEMO_SCRIPT.md`)
