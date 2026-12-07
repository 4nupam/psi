# Requirements Traceability Matrix (RTM)

This document maps every mandatory and recommended requirement from `AI_Knowledge_Decision_Assistant_Assignment.pdf` and the engineering specification to its responsible module, implementation status, test case, and documentation reference.

> **Legend — Status**: `Planned` | `In Progress` | `Implemented` | `Verified`  
> **Legend — Priority**: `Mandatory` | `Recommended`

---

## 1. Multi-Tenancy & Organization Accounts

| Req ID | Requirement Description | Priority | Responsible Module | Status | Related Test Case | Documentation Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-MT-01 | Serve multiple independent organizations as a multi-tenant SaaS | Mandatory | `backend/app/modules/auth`, `organizations` | Verified | `tests/integration/test_auth.py` | `ARCHITECTURE.md` §6, `DATABASE_DESIGN.md` |
| REQ-MT-02 | Strict isolation of PDFs, chunks, embeddings, assistants, and usage logs per organization | Mandatory | All repositories + PostgreSQL RLS | Verified | `tests/integration/test_tenant_isolation.py` | `SECURITY.md` §2, `DATABASE_DESIGN.md` |
| REQ-MT-03 | Organization registration and admin user creation | Mandatory | `backend/app/modules/auth/router.py`, `service.py` | Verified | `tests/integration/test_auth.py::test_register_login_me_and_logout_flow` | `API_REFERENCE.md` §2 |
| REQ-MT-04 | Organization login, logout, and current-session inspection via JWT | Mandatory | `backend/app/modules/auth/` | Verified | `tests/integration/test_auth.py::test_register_login_me_and_logout_flow` | `API_REFERENCE.md` §2, `SECURITY.md` §3 |
| REQ-MT-05 | Protected organization dashboard routes (frontend & backend) | Mandatory | `backend/app/core/deps.py`, `frontend/src/components/dashboard/dashboard-shell.tsx` | Verified | `tests/integration/test_auth.py` + `npm run build` | `ARCHITECTURE.md` §3, §7 |

---

## 2. Knowledge Base & PDF Processing Pipeline

| Req ID | Requirement Description | Priority | Responsible Module | Status | Related Test Case | Documentation Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-KB-01 | Upload PDF documents to organization knowledge base | Mandatory | `backend/app/modules/documents/router.py` | Verified | `tests/integration/test_documents.py::test_document_upload_list_get_delete_and_limits` | `API_REFERENCE.md` §4 |
| REQ-KB-02 | Enforce maximum **10 PDF documents** per organization with meaningful error | Mandatory | `backend/app/modules/documents/service.py` | Verified | `tests/integration/test_documents.py::test_document_upload_list_get_delete_and_limits` | `ARCHITECTURE.md` §8 |
| REQ-KB-03 | Enforce maximum **20 pages** per PDF with meaningful error | Mandatory | `backend/app/modules/documents/validator.py` | Verified | `tests/unit/test_pdf_validation.py::test_rejects_pdf_over_20_pages` | `ARCHITECTURE.md` §8 |
| REQ-KB-04 | Enforce maximum **10 MB** file size per PDF with meaningful error | Mandatory | `backend/app/modules/documents/validator.py` | Verified | `tests/unit/test_pdf_validation.py::test_rejects_oversized_pdf_over_10mb` | `ARCHITECTURE.md` §8 |
| REQ-KB-05 | Validate MIME type, `%PDF-` magic bytes, PDF structure, and duplicate detection | Mandatory | `backend/app/modules/documents/validator.py` | Verified | `tests/unit/test_pdf_validation.py`, `tests/integration/test_documents.py` | `SECURITY.md` §4 |
| REQ-KB-06 | View uploaded documents and basic metadata (filename, size, pages, status, timestamps) | Mandatory | `backend/app/modules/documents/` | Verified | `tests/integration/test_documents.py::test_document_upload_list_get_delete_and_limits` | `API_REFERENCE.md` §4 |
| REQ-KB-07 | Delete documents safely (DB cascade + storage cleanup) and allow replacement within limits | Mandatory | `backend/app/modules/documents/service.py` | Verified | `tests/integration/test_documents.py::test_document_upload_list_get_delete_and_limits` | `ARCHITECTURE.md` §8 |
| REQ-KB-08 | Durable background job queue (`document_processing_jobs`) + worker process (not `BackgroundTasks`) | Mandatory | `backend/app/modules/jobs/`, `backend/app/worker.py` | Verified | `tests/integration/test_jobs.py::test_worker_processes_pdf_into_indexed_page_chunks` | `ARCHITECTURE.md` §8, `DATABASE_DESIGN.md` |
| REQ-KB-09 | Track document lifecycle states (`uploaded`, `queued`, `processing`, `indexed`, `failed`, `deleting`) | Mandatory | `backend/app/db/models.py` | Verified | `tests/integration/test_jobs.py` | `DATABASE_DESIGN.md` |
| REQ-KB-10 | Extract text with PyMuPDF (`pymupdf`) preserving page numbers | Mandatory | `backend/app/modules/ingestion/extractor.py` | Verified | `tests/unit/test_chunker.py::test_extractor_preserves_exact_page_numbers` | `AI_ARCHITECTURE.md` §2 |
| REQ-KB-11 | Page-aware chunking preserving `document_id`, `original_filename`, `page_number`, `chunk_index` | Mandatory | `backend/app/modules/ingestion/chunker.py` | Verified | `tests/unit/test_chunker.py::test_page_aware_chunker_never_merges_across_pages` | `AI_ARCHITECTURE.md` §3 |
| REQ-KB-12 | Generate embeddings with Sentence Transformers and store in PostgreSQL `pgvector` | Mandatory | `backend/app/modules/ingestion/embedder.py`, `processor.py` | Verified | `tests/integration/test_jobs.py::test_worker_processes_pdf_into_indexed_page_chunks` | `AI_ARCHITECTURE.md` §3 |

---

## 3. Retrieval, AI Orchestration & System 1 Decision Engine

| Req ID | Requirement Description | Priority | Responsible Module | Status | Related Test Case | Documentation Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-AI-01 | Tenant-filtered hybrid retrieval (pgvector cosine similarity + PostgreSQL FTS + RRF + reranking) | Mandatory | `backend/app/modules/retrieval/service.py` | Verified | `tests/integration/test_retrieval.py::test_hybrid_retrieval_is_strictly_tenant_scoped` | `AI_ARCHITECTURE.md` §4 |
| REQ-AI-02 | LLM provider abstraction with Google Gemini API (`google-genai`) as primary provider | Mandatory | `backend/app/modules/ai/llm_provider.py` | Verified | `tests/unit/test_orchestrator.py` | `AI_ARCHITECTURE.md` §6 |
| REQ-AI-03 | Structured Pydantic outputs for question understanding, intent classification, and decomposition | Mandatory | `backend/app/modules/ai/schemas.py`, `orchestrator.py` | Verified | `tests/unit/test_orchestrator.py` | `AI_ARCHITECTURE.md` §6 |
| REQ-AI-04 | Do NOT depend on a single LLM prompt for all decisions; separate LLM, System 1, and app logic | Mandatory | `backend/app/modules/ai/orchestrator.py`, `decision_engine/` | Verified | `tests/unit/test_orchestrator.py::test_orchestrator_runs_full_collaborative_pipeline` | `AI_ARCHITECTURE.md` §1 |
| REQ-AI-05 | Use specialized System 1 decision models (Laya non-autoregressive model behind provider interface) | Mandatory | `backend/app/modules/decision_engine/providers.py` | Verified | `tests/unit/test_decision_engine.py` | `AI_ARCHITECTURE.md` §5 |
| REQ-AI-06 | Demonstrate at least two distinct structured decision types (`Boolean/Noul`, `Choice`, plus `Score`) | Mandatory | `backend/app/modules/decision_engine/` | Verified | `tests/unit/test_decision_engine.py::test_concurrent_system1_execution_and_disqualifier_aggregation` | `AI_ARCHITECTURE.md` §5 |
| REQ-AI-07 | Execute independent decisions concurrently (`asyncio.gather` / bounded executor) | Recommended | `backend/app/modules/decision_engine/runner.py` | Verified | `tests/unit/test_decision_engine.py::test_concurrent_system1_execution_and_disqualifier_aggregation` | `AI_ARCHITECTURE.md` §6 |
| REQ-AI-08 | Derive rules from retrieved policy evidence rather than hardcoding org-specific policies | Mandatory | `backend/app/modules/ai/orchestrator.py`, `decision_engine/` | Verified | `tests/unit/test_orchestrator.py` | `AI_ARCHITECTURE.md` §6 |
| REQ-AI-09 | Combine independent decisions using deterministic application logic (including `indeterminate` handling) | Mandatory | `backend/app/modules/decision_engine/aggregator.py` | Verified | `tests/unit/test_decision_engine.py` | `AI_ARCHITECTURE.md` §6 |
| REQ-AI-10 | Generate grounded final natural-language answer with validated document name & page references | Mandatory | `backend/app/modules/ai/orchestrator.py`, `citation_validator.py` | Verified | `tests/unit/test_citation_validator.py`, `tests/unit/test_orchestrator.py` | `AI_ARCHITECTURE.md` §7 |
| REQ-AI-11 | Never fabricate answers or citations when knowledge base lacks required information | Mandatory | `backend/app/modules/ai/citation_validator.py`, `orchestrator.py` | Verified | `tests/unit/test_orchestrator.py::test_orchestrator_returns_insufficient_information_when_no_chunks` | `AI_ARCHITECTURE.md` §7 |
| REQ-AI-12 | Never expose private LLM chain-of-thought; expose only structured decision summaries & explanations | Mandatory | `backend/app/modules/ai/schemas.py` | Verified | `tests/unit/test_orchestrator.py` | `SECURITY.md` §6 |

---

## 4. Assistant URL, Iframe Embedding & Public Visitor Experience

| Req ID | Requirement Description | Priority | Responsible Module | Status | Related Test Case | Documentation Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-AS-01 | Generate unique, secure, non-guessable assistant URL per organization | Mandatory | `backend/app/modules/assistants/` | Verified | `tests/integration/test_assistants.py::test_assistant_creation_embed_and_token_regeneration` | `ARCHITECTURE.md` §11 |
| REQ-AS-02 | Assistant token must not expose passwords, API keys, or private document contents | Mandatory | `backend/app/core/security.py` | Verified | `tests/unit/test_security.py` | `SECURITY.md` §3 |
| REQ-AS-03 | Regenerate assistant token and immediately invalidate old token | Mandatory | `backend/app/modules/assistants/service.py` | Verified | `tests/integration/test_assistants.py::test_assistant_creation_embed_and_token_regeneration` | `API_REFERENCE.md` §6 |
| REQ-AS-04 | Assistant token cannot access administrative APIs or another org's resources | Mandatory | `backend/app/core/deps.py` | Verified | `tests/integration/test_tenant_isolation.py` | `SECURITY.md` §2 |
| REQ-AS-05 | Public visitor chat interface accessible without login (`/assistant/[token]`) | Mandatory | `backend/app/modules/public/router.py`, `frontend/src/app/assistant/[token]/` | Verified | `tests/integration/test_assistants.py` + `npm run build` | `ARCHITECTURE.md` §11 |
| REQ-AS-06 | Provide iframe embed code (and optional JS snippet) in dashboard | Mandatory | `backend/app/modules/assistants/router.py`, `frontend/src/app/dashboard/assistant/` | Verified | `tests/integration/test_assistants.py` + `npm run build` | `ARCHITECTURE.md` §11 |
| REQ-AS-07 | Provide external HTML / standalone page demonstrating iframe embedding | Mandatory | `frontend/src/app/demo/external-embed/`, `examples/external_embed_demo.html` | Verified | `npm run build` + external HTML demo | `ARCHITECTURE.md` §11 |
| REQ-AS-08 | Rate-limit public assistant endpoints and validate non-empty visitor questions | Mandatory | `backend/app/core/rate_limit.py`, `schemas.py` | Verified | `tests/integration/test_error_handling.py` | `SECURITY.md` §5 |
| REQ-AS-09 | Track usage metrics (`asked`, `answered`, `insufficient_information`, `needs_human_review`, `error`) | Recommended | `backend/app/modules/usage/` | Verified | `tests/integration/test_tenant_isolation.py` | `DATABASE_DESIGN.md` |

---

## 5. Frontend, Error Handling, Testing & Submission

| Req ID | Requirement Description | Priority | Responsible Module | Status | Related Test Case | Documentation Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-FE-01 | Next.js App Router + React + strict TypeScript + Tailwind + Framer Motion + RHF + Zod + TanStack Query + Lucide | Mandatory | `frontend/` | Verified | `npm run typecheck`, `npm run lint`, `npm run build` | `ARCHITECTURE.md` §3 |
| REQ-FE-02 | Meaningful Framer Motion animations tied to real backend states; respect `prefers-reduced-motion` | Mandatory | `frontend/src/components/` | Verified | `MotionConfig reducedMotion="user"` + `npm run build` | `ARCHITECTURE.md` §3 |
| REQ-ERR-01 | Graceful error handling for invalid PDF, limits, invalid token, empty question, no knowledge, LLM/System 1/job failures | Mandatory | `backend/app/core/exceptions.py`, `frontend/src/lib/api/client.ts` | Verified | `tests/integration/test_error_handling.py`, `test_jobs.py`, `test_orchestrator.py` | `ARCHITECTURE.md` §12 |
| REQ-DATA-01 | Seed at least 2 organizations, 2–3 PDFs each, and 10+ test questions (2+ multi-condition, 1+ multi-decision, 1+ unknown) | Mandatory | `backend/scripts/seed_demo_data.py`, `sample_data/` | Verified | `tests/integration/test_qa_scenarios.py` | `README.md` |
| REQ-DOC-01 | Complete synchronized docs (`README.md` + `docs/*.md` files), Docker setup, `.env.example`, demo video script | Mandatory | `README.md`, `docs/`, `docker-compose.yml` | Verified | Doc audit + `CHECKLIST.md` | `CHECKLIST.md`, `PROGRESS.md` |
