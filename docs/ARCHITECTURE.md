# System Architecture

## 1. System Overview

**AI Knowledge & Decision Assistant** is a multi-tenant SaaS platform that enables organizations to turn internal PDF knowledge bases into embeddable AI assistants. Unlike standard PDF chatbots that rely on a single generative LLM prompt for every step, the platform separates:

1. **Tenant-Isolated Hybrid Retrieval** (PostgreSQL + `pgvector` + PostgreSQL FTS),
2. **LLM Question Understanding, Decomposition & Grounded Synthesis** (Google Gemini via `google-genai`),
3. **Specialized System 1 Decision Models** (**Laya** non-autoregressive decision engine executing typed `Choice`, `Noul`/Boolean, and `Score` models concurrently), and
4. **Deterministic Application Logic** (rule predicate verification, decision aggregation, citation validation, and unknown-answer abstention).

---

## 2. Architecture Style & Justification

We adopt a **Modular Monolithic Architecture**:

- **Single Next.js Frontend** (App Router, TypeScript strict mode, Tailwind CSS, Framer Motion, TanStack Query).
- **Single FastAPI Backend** organized into strictly bounded domain modules (`auth`, `documents`, `jobs`, `ingestion`, `retrieval`, `ai`, `decision_engine`, `assistants`, `usage`).
- **Durable In-Repo Worker Process** (`python -m app.worker`) polling the PostgreSQL `document_processing_jobs` table using `SELECT ... FOR UPDATE SKIP LOCKED` rather than ephemeral `FastAPI BackgroundTasks`.
- **Single PostgreSQL 16 + pgvector Database** serving relational state, vector embeddings, full-text search, and durable job queues.

**Justification**: For an MVP requiring strict transactional consistency (e.g., atomic document status + chunk indexing + job state), low operational overhead, and zero distributed-network serialization tax between retrieval, decision models, and orchestration, a modular monolith delivers clean domain boundaries without microservice complexity.

---

## 3. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Surfaces"]
        Admin["Organization Admin Browser<br/>(Dashboard, KB, Embed UI)"]
        Visitor["Visitor Browser<br/>(Public URL /assistant/[token])"]
        ExtSite["External Host Website<br/>(iframe -> /embed/[token])"]
    end

    subgraph Frontend["Next.js App Router (Port 3000)"]
        DashPages["Protected Dashboard Routes<br/>/dashboard/*"]
        PublicChat["Public Chat & Embed Routes<br/>/assistant/[token], /embed/[token]"]
        APIClient["Typed API Client + TanStack Query"]
    end

    subgraph Backend["FastAPI Modular Monolith (Port 8000)"]
        API["REST API Layer (/api/v1/*)"]
        AuthMod["Auth & Tenant Context"]
        DocMod["Documents & Validation"]
        AssistantMod["Assistants & Token Service"]
        Orchestrator["AI Orchestration Layer"]
        RetrievalMod["Hybrid Retrieval Service"]
        DecisionMod["System 1 Decision Engine<br/>(Laya + Predicate Evaluator)"]
        LLMProvider["LLM Provider (Gemini API)"]
    end

    subgraph Worker["Durable Background Worker"]
        JobPoller["Job Poller (SKIP LOCKED)"]
        Extractor["PyMuPDF Page Extractor"]
        Chunker["Page-Aware Chunker"]
        Embedder["SentenceTransformers<br/>(BAAI/bge-small-en-v1.5)"]
    end

    subgraph Storage["Data & File Storage"]
        PG[("PostgreSQL 16 + pgvector<br/>Relational + Vectors + FTS + Jobs + RLS")]
        Files[("Private PDF Storage<br/>org_<id>/<doc_id>.pdf")]
    end

    Admin --> DashPages --> APIClient
    Visitor --> PublicChat --> APIClient
    ExtSite --> PublicChat
    APIClient -->|HTTPS / JSON| API

    API --> AuthMod
    API --> DocMod
    API --> AssistantMod
    API --> Orchestrator

    DocMod --> Files
    DocMod --> PG
    AssistantMod --> PG

    JobPoller --> PG
    JobPoller --> Extractor --> Chunker --> Embedder --> PG
    Extractor --> Files

    Orchestrator --> RetrievalMod --> PG
    Orchestrator --> LLMProvider
    Orchestrator --> DecisionMod
```

---

## 4. Backend Modular Architecture

```mermaid
flowchart LR
    subgraph Presentation["API / Presentation Layer"]
        R1["auth/router.py"]
        R2["documents/router.py"]
        R3["jobs/router.py"]
        R4["assistants/router.py"]
        R5["public/router.py"]
        R6["usage/router.py"]
    end

    subgraph Core["Cross-Cutting Core"]
        CFG["config.py"]
        SEC["security.py (JWT, Argon2, Fernet)"]
        DEPS["deps.py (Auth & Tenant Deps)"]
        RL["rate_limit.py"]
        ERR["exceptions.py"]
    end

    subgraph Domain["Domain & Application Services"]
        S1["AuthService"]
        S2["DocumentService + PDFValidator"]
        S3["AssistantService + TokenService"]
        S4["UsageService"]
    end

    subgraph AIPipeline["AI, Retrieval & Decision Layers"]
        ORCH["AIOrchestrator"]
        RET["HybridRetrievalService"]
        DE["DecisionEngine + Aggregator"]
        LLM["GeminiProvider (LLMProtocol)"]
        SYS1["LayaProvider (System1Protocol)"]
    end

    subgraph Data["Repository / Data Access Layer"]
        REP1["Org & User Repos"]
        REP2["Document & Job Repos"]
        REP3["Chunk Vector/FTS Repo"]
        REP4["Assistant & Usage Repos"]
    end

    Presentation --> Core
    Presentation --> Domain
    R5 --> ORCH
    Domain --> Data
    ORCH --> RET --> REP3
    ORCH --> LLM
    ORCH --> DE --> SYS1
    ORCH --> REP4
```

### Layering Rules
1. **Routers** parse/validate HTTP payloads via Pydantic v2 and invoke Services/Orchestrators. No SQL or Gemini calls in routers.
2. **Services** enforce business rules (10-PDF limit, token rotation, ownership checks) and coordinate repositories.
3. **Repositories** encapsulate all SQLAlchemy 2.x queries and enforce mandatory `organization_id` filtering + PostgreSQL RLS context.
4. **AI & Decision Modules** communicate exclusively via typed Pydantic contracts (`QueryPlan`, `RetrievedChunk`, `DecisionSpec`, `DecisionResult`, `AssistantAnswer`).

---

## 5. Frontend Architecture

Built with Next.js App Router (`frontend/src/`):
- **Server/Client Separation**: Route layouts and static shells use Server Components; interactive dashboard panels, forms (`react-hook-form` + `zod`), drag-and-drop upload, polling (`TanStack Query`), and Framer Motion animations live in cleanly scoped Client Components.
- **State Management**:
  - Server state: TanStack Query with typed query keys (`['documents']`, `['job', jobId]`, `['assistants']`, `['usage']`), automatic polling while jobs are `queued`/`processing`.
  - Auth state: Auth context backed by `/api/v1/auth/me` and HTTP-only cookie / bearer token storage.
- **Animation Discipline**: Wrapped in `<MotionConfig reducedMotion="user">`. Every animation maps to real backend state transitions (file drag-over, byte upload progress, worker stage indicator, token reveal, chat message arrival, citation drawer).

---

## 6. Multi-Tenant Architecture & Data Flow

```mermaid
flowchart TD
    Req["Incoming Request"] --> Type{"Route Type?"}
    Type -->|Admin API /api/v1/documents, assistants, usage| JWT["Verify Admin JWT<br/>Extract user_id + org_id"]
    Type -->|Public API /api/v1/public/assistants/:token/*| Tok["SHA-256(token) Lookup<br/>in assistants table"]

    JWT -->|Invalid / Missing| E401["401 Unauthorized"]
    Tok -->|Not Found / Inactive| E404["401/404 Invalid Token"]

    JWT -->|Valid| Bind["Bind TenantContext(org_id)<br/>SQL set_config('app.current_organization_id', org_id)"]
    Tok -->|Valid| Bind

    Bind --> Repo["Repository Queries<br/>WHERE organization_id = :org_id<br/>+ PostgreSQL RLS Policy"]
    Repo --> Isolated["Isolated Org Data Only<br/>(PDFs, Chunks, Assistants, Usage)"]
```

- Every tenant-owned record stores `organization_id`.
- Assistant tokens are strictly scoped to public Q&A (`GET /public/assistants/{token}`, `POST /public/assistants/{token}/ask`) and are rejected by all admin endpoints.

---

## 7. Authentication & Authorization

- **Admin Auth**: Email + password registration creates an `Organization` and an admin `User` atomically. Passwords hashed with Argon2id. JWTs carry `sub`, `org_id`, `role`, `token_type="admin_access"`.
- **Visitor Auth**: None required. Visitors present an opaque random assistant token (`ast_<urlsafe_32bytes>`).

---

## 8. PDF Processing Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor Admin
    participant API as FastAPI Documents API
    participant Val as PDF Validator
    participant Disk as Private Storage
    participant DB as PostgreSQL
    participant Worker as Ingestion Worker

    Admin->>API: POST /api/v1/documents/upload (PDF)
    API->>DB: Check org doc count < 10
    API->>Val: Check size <= 10MB, MIME, %PDF- bytes, PyMuPDF parse, pages <= 20, SHA-256 dup
    alt Validation fails
        Val-->>API: 400/413/422 Structured Error
        API-->>Admin: Meaningful validation message
    else Valid PDF
        API->>Disk: Write org_<uuid>/<doc_uuid>.pdf
        API->>DB: Insert Document(status='queued') + Job(status='queued')
        API-->>Admin: 202 Accepted (document_id, job_id)
    end

    loop Every 1.5s
        Worker->>DB: Claim queued job (FOR UPDATE SKIP LOCKED)
        Worker->>DB: Update job stage='extracting_text', doc status='processing'
        Worker->>Disk: Read PDF via PyMuPDF (page-by-page)
        Worker->>Worker: Page-aware chunking (preserving page_number, chunk_index)
        Worker->>DB: Update stage='generating_embeddings'
        Worker->>Worker: SentenceTransformers batch encode (384-d)
        Worker->>DB: Transaction: INSERT chunks + UPDATE doc status='indexed' + job='succeeded'
    end
```

---

## 9. RAG & Question-Answering Pipeline

```mermaid
flowchart LR
    Q["Visitor Question"] --> Val["1. Validate Token & Input<br/>(Non-empty, Rate Limit)"]
    Val --> KU["2. LLM Query Understanding<br/>(Intent, Facts, Search Queries)"]
    KU --> RET["3. Tenant Hybrid Retrieval<br/>(pgvector HNSW + FTS GIN + RRF + Rerank)"]
    RET --> Check{"Relevant Evidence<br/>Found?"}
    Check -->|No| Unk["Return Insufficient Info<br/>(No Fabrication, Human Review Flag)"]
    Check -->|Yes| DecCheck{"Structured Decisions<br/>Required?"}
    DecCheck -->|No| Gen["6. LLM Grounded Answer"]
    DecCheck -->|Yes| Decomp["4. LLM Decompose into<br/>Typed Decisions + Policy Rules"]
    Decomp --> Sys1["5. Concurrent System 1 Execution<br/>(Laya Choice/Noul/Score + Predicate Eval)"]
    Sys1 --> Agg["Deterministic Aggregator<br/>(Combine Results / Handle Abstain)"]
    Agg --> Gen
    Gen --> Cit["7. Citation Validator<br/>(Verify doc_name & page_number)"]
    Cit --> Log["8. Log Usage & Return Response"]
```

---

## 10. LLM + System 1 Decision Pipeline

```mermaid
flowchart TB
    Q["User Question:<br/>'I'm in 2nd year, GPA 8.5, have sports scholarship. Am I eligible?'"]
    Q --> LLM1["Gemini LLM (Structured Output)<br/>Extracts user_facts={year:2, gpa:8.5, sports_scholarship:true}<br/>Identifies policy topics needed"]
    LLM1 --> RAG["Tenant Retrieval:<br/>Scholarship_Rules.pdf (Page 4)"]
    RAG --> LLM2["Gemini LLM (Decomposition Plan)<br/>Maps retrieved rules -> 3 independent checks:<br/>1. Year Rule (Choice/Predicate)<br/>2. GPA Rule (Numeric Predicate + Laya Score)<br/>3. Existing Scholarship Exclusion (Laya Noul/Boolean)"]

    subgraph Parallel["Concurrent Decision Execution (asyncio.gather)"]
        D1["Decision 1: Year Eligibility<br/>Boolean / Set Check"]
        D2["Decision 2: GPA Threshold<br/>Rule Predicate + Laya Score"]
        D3["Decision 3: Exclusion Check<br/>Laya System 1 Noul (Yes/No)"]
    end

    LLM2 --> D1
    LLM2 --> D2
    LLM2 --> D3

    D1 --> Agg["Deterministic Application Logic<br/>Combine: ALL_OF(true, true, false) -> NOT ELIGIBLE<br/>Reason: Disqualified by existing sports scholarship"]
    D2 --> Agg
    D3 --> Agg

    Agg --> LLM3["Gemini LLM (Final Synthesis)<br/>Turns structured results + chunks into clear answer<br/>Attaches Scholarship_Rules.pdf — Page 4"]
```

*(Full details of Laya vs LLM vs Deterministic Logic are in [AI_ARCHITECTURE.md](file:///Users/anupam/Desktop/psi/docs/AI_ARCHITECTURE.md).)*

---

## 11. Assistant Token & Iframe Embedding Architecture

```mermaid
sequenceDiagram
    actor HostUser as External Website Visitor
    participant HostPage as External Webpage (HTML / Next Demo)
    participant Iframe as Next.js /embed/[token]
    participant Backend as FastAPI /api/v1/public/assistants/:token

    HostPage->>Iframe: <iframe src="http://localhost:3000/embed/ast_..." />
    Iframe->>Backend: GET /api/v1/public/assistants/{token}
    Backend-->>Iframe: {assistant_name, welcome_message, org_name, theme}
    HostUser->>Iframe: Submits natural-language question
    Iframe->>Backend: POST /api/v1/public/assistants/{token}/ask
    Backend-->>Iframe: {answer, citations, decisions, answer_status, needs_human_review}
    Iframe-->>HostUser: Renders answer + Decision badges + Page Citations
```

- **Embed Isolation**: `/embed/[token]` is a dedicated minimal-chrome route without dashboard navigation, cookies, or admin state. It sends `Content-Security-Policy: frame-ancestors *` (while `/dashboard/*` blocks framing via `frame-ancestors 'self'`).
- **Two Embed Options**:
  1. Direct `<iframe>` snippet (recommended zero-dependency embed).
  2. Lightweight JS launcher script snippet (`<div id="..."></div><script ...>`) injecting a floating chat launcher iframe.

---

## 12. Error Handling, Logging & Observability

- **Structured JSON Logging**: `structlog` / Python `logging` JSON formatter binding `request_id`, `organization_id` (when resolved), `assistant_id`, `latency_ms`, and `stage`.
- **Error Envelope**: Every error returns `{ "error": { "code": "...", "message": "...", "details": ..., "request_id": "..." } }`.
- **Resilience**: Gemini API calls implement configurable timeouts, exponential backoff retries (with jitter) for `429`/`5xx`, and graceful fallback error status (`status: "error"` / `needs_human_review: true`) without crashing the endpoint.

---

## 13. Deployment Architecture & Scalability

- **Local Development**: `docker-compose.yml` (`db` pgvector:pg16, `backend` FastAPI, `worker` Ingestion Worker, `frontend` Next.js) AND native macOS PostgreSQL@16 + `pgvector` + Python 3.12 + Node 22 run instructions.
- **Scalability Path**:
  - Horizontal scaling of stateless FastAPI API replicas behind a load balancer.
  - Multiple ingestion worker replicas safely claiming jobs via `FOR UPDATE SKIP LOCKED`.
  - Preloaded SentenceTransformer and Laya System 1 model singletons per worker/API process with bounded thread-pool execution (`asyncio.Semaphore`).
  - Moving in-memory rate-limit counters and embedding cache to Redis when scaling beyond one API instance.

---

## 14. Trade-offs & Known Limitations (MVP)

1. **In-Memory Rate Limiter**: Sufficient for single-node MVP; multi-replica production should swap to Redis-backed sliding window.
2. **Local Disk Storage**: Private PDFs live on local volume (`backend/storage/`); production deployment should plug an `S3StorageBackend` behind our `FileStorage` protocol.
3. **Scanned / Image-Only PDFs**: PyMuPDF extracts embedded text; OCR (Tesseract/Vision) is out of scope for MVP and returns a clear validation error if a PDF yields zero extractable text.
4. **Laya Model Cold Start**: First startup downloads `convaiinnovations/laya-typed-decisions` (~807 MB) and `BAAI/bge-small-en-v1.5` (~130 MB) into HuggingFace cache; subsequent startups load from local cache in ~2–3 seconds.
