# Demo Video Walkthrough Script (Target: 10–12 Minutes)

This script covers every mandatory section required by Section 16 of the assignment PDF.

---

## Segment 1 — Introduction & System Overview (0:00 – 1:30)
- **Visual**: Show [README.md](file:///Users/anupam/Desktop/psi/README.md) architecture diagram and running application landing page (`http://localhost:3000`).
- **Narration**:
  - Introduce **DecisionKB**: a multi-tenant AI Knowledge & Decision Assistant SaaS built as a modular monolith (Next.js App Router, FastAPI, PostgreSQL 16 + `pgvector`, Google Gemini, and Laya System 1 decision models).
  - Emphasize the core engineering thesis: *not every question is a text-generation problem*. Instead of one LLM prompt doing everything, we separate retrieval, LLM understanding/decomposition, System 1 non-autoregressive decisions (`Choice`, `Noul`/Boolean, `Score`), and deterministic application aggregation + citation verification.

## Segment 2 — Organization Onboarding & Knowledge Base Ingestion (1:30 – 4:00)
- **Visual**:
  1. Register or log in as **Apex University** (`admin@apex.edu`) at `/login`.
  2. Navigate to `/dashboard` showing quota (`3/10`), indexed documents, and usage analytics.
  3. Open `/dashboard/knowledge-base`:
     - Show `Scholarship_Rules.pdf`, `Campus_Housing_Policy.pdf`, `Academic_Appeal_Procedure.pdf`.
     - Demonstrate drag-and-drop PDF upload with real byte upload progress and live worker stage polling (`extracting_text` → `chunking` → `generating_embeddings` → `indexing_vectors` → `indexed`).
     - Demonstrate validation error handling (e.g., uploading a >20-page PDF or non-PDF returns a clear user-facing error).

## Segment 3 — Assistant URL Generation & External Iframe Embedding (4:00 – 6:00)
- **Visual**:
  1. Navigate to `/dashboard/assistant`.
  2. Show the unique public visitor URL (`http://localhost:3000/assistant/ast_...`) and masked token prefix.
  3. Click **Copy Snippet** on the `<iframe>` tab.
  4. Open `/demo/external-embed` (and `examples/external_embed_demo.html`) to demonstrate the assistant running inside an isolated third-party iframe without visitor authentication.
  5. Mention **Regenerate Token** (and how it immediately invalidates old URLs) and CSP headers (`frame-ancestors *` on `/embed/*` vs `frame-ancestors 'self'` on `/dashboard/*`).

## Segment 4 — Architecture & AI Decision Flow Deep Dive (6:00 – 9:30)
- **Visual**: Open Apex University's public assistant (`/assistant/ast_...`) and ask:
  > *"I'm in second year, my GPA is 8.5, and I already have a sports scholarship. Am I eligible for the Merit Scholarship?"*
- **Walk through each step while showing the response & System 1 Decision Breakdown**:
  1. **Token Validation & Tenant Binding**: `SHA-256(token)` resolves Apex University and binds PostgreSQL RLS (`app.current_organization_id`).
  2. **Stage 1 (Gemini LLM)**: Classifies `multi_condition_decision` and extracts `{year: 2, gpa: 8.5, has_sports_scholarship: true}`.
  3. **Stage 2 (Hybrid Retrieval)**: `pgvector` HNSW + PostgreSQL `tsvector` FTS + RRF returns `Scholarship_Rules.pdf` Pages 2–3.
  4. **Stage 3 (Gemini Decomposition)**: Emits independent typed decision tasks grounded in those chunks.
  5. **Stage 4 (Concurrent System 1 + Predicate Execution)**: `DecisionRunner` runs checks concurrently via `asyncio.gather` — GPA check (`8.5 >= 8.0`), Academic Year check (`2 in {2, 3}`), Sports Scholarship Exclusion (`is_disqualifier=True`), and Laya System 1 `Score` policy alignment.
  6. **Stage 5 (Deterministic Aggregation & Citation Validation)**: Disqualifier overrides pass checks → `ineligible`; Gemini synthesizes natural-language answer; `CitationValidator` verifies `Scholarship_Rules.pdf — Page 2` & `Page 3`.
- Also ask a **Comparison** question (*"Compare Merit Scholarship vs Research Fellowship"*) and an **Unknown** question (*"What is NovaCare Health's dental coverage?"* → returns `insufficient_information` with zero fabricated citations).

## Segment 5 — Multi-Tenant Isolation Proof (9:30 – 11:30)
- **Visual**:
  1. Open **NovaCare Health**'s assistant URL (`ast_...`) in a second tab.
  2. Ask NovaCare's assistant: *"What is NovaCare's annual dental cap and parental leave eligibility for 40 hrs/week, 18 months tenure?"* → answers from `Employee_Benefits_Guide.pdf` Pages 1 & 3.
  3. Ask NovaCare's assistant about Apex University's Merit Scholarship → returns `insufficient_information`.
  4. Briefly show terminal running `pytest -v` highlighting `tests/integration/test_tenant_isolation.py` and `tests/integration/test_qa_scenarios.py` passing.
